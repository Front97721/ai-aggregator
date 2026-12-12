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
.chat-page { display: flex; flex-direction: column; height: 100vh; }
.messages { flex: 1; padding: 12px; }
.msg { margin-bottom: 12px; display: flex; }
.msg.user { justify-content: flex-end; }
.bubble { background: #fff; padding: 10px 12px; border-radius: 10px; font-size: 14px; max-width: 80%; line-height: 1.6; }
.msg.user .bubble { background: #1677ff; color: #fff; }
.input-bar { display: flex; padding: 10px; background: #fff; align-items: center; gap: 8px; }
.input { flex: 1; border: 1px solid #e5e5e5; border-radius: 20px; padding: 8px 12px; font-size: 14px; }
.send { background: #1677ff; color: #fff; border-radius: 20px; }
</style>
