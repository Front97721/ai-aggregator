<template>
  <view class="chat-page">
    <scroll-view scroll-y class="messages" :scroll-top="scrollTop">
      <view v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
        <text class="bubble">{{ m.content }}</text>
      </view>
    </scroll-view>
    <view class="input-bar">
      <input v-model="draft" class="input" placeholder="说点什么…" @confirm="send" />
      <button class="send" :disabled="streaming" @tap="send">发送</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { getModelsCached } from '../../api/request'
import { streamChat } from '../../utils/stream'

interface Msg { role: 'user' | 'assistant'; content: string }
const messages = ref<Msg[]>([])
const draft = ref('')
const streaming = ref(false)
const scrollTop = ref(0)
const modelId = ref<string | null>(null)
let cancel: (() => void) | null = null

getModelsCached('text.chat').then((list) => {
  modelId.value = list.defaultModelId
})

function scrollToBottom() {
  nextTick(() => { scrollTop.value = 999999 })
}

function send() {
  const text = draft.value.trim()
  if (!text || streaming.value) return
  messages.value.push({ role: 'user', content: text })
  draft.value = ''
  messages.value.push({ role: 'assistant', content: '' })
  const aiIndex = messages.value.length - 1
  streaming.value = true
  scrollToBottom()

  cancel = streamChat(
    { messages: messages.value.slice(0, -1).map((m) => ({ role: m.role, content: m.content })), modelId: modelId.value },
    {
      onDelta: (delta) => {
        messages.value[aiIndex].content += delta
        scrollToBottom()
      },
      onDone: () => { streaming.value = false },
      onError: (err) => {
        messages.value[aiIndex].content += `\n[错误] ${err.message}`
        streaming.value = false
      }
    }
  )
}
</script>

<style scoped>
.chat-page { display: flex; flex-direction: column; height: 100vh; background: #0b0f1a; }
.messages { flex: 1; padding: 16px; }
.msg { margin-bottom: 12px; display: flex; }
.msg.user { justify-content: flex-end; }
.bubble {
  background: rgba(30, 41, 62, .9); padding: 10px 12px; border-radius: 14px;
  font-size: 14px; max-width: 80%; line-height: 1.6; color: #e8f1f8;
}
.msg.user .bubble { background: linear-gradient(120deg, #3ce6b4, #2fd0c2); color: #052a22; }
.input-bar { display: flex; padding: 10px 16px; background: rgba(20, 27, 42, .95); align-items: center; gap: 8px; }
.input { flex: 1; border: 1px solid rgba(255,255,255,.1); border-radius: 999px; padding: 9px 14px; font-size: 14px; color: #eef3f8; }
.send { background: linear-gradient(140deg, #3ce9b4, #1fb8c9); color: #05231b; border-radius: 999px; }
</style>
