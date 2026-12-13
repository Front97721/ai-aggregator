<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'
import ModelDropdown from '../../components/ModelDropdown.vue'
import { ApiError, ensureToken, getModelsCached, request } from '../../api/request'
import type { ModelItem } from '../../api/types'
import { streamChat } from '../../utils/stream'

interface Message { id: number; role: 'user' | 'assistant'; content: string; streaming?: boolean }

const roles = ['文案创作', '提示词优化', '问答学习', '编程助手']
const role = ref('提示词优化')
const input = ref('')
const sending = ref(false)
const resultText = ref('未来城市夜景，雨后霓虹街道，低机位广角镜头，潮湿地面反射灯光，电影感调色，丰富但清晰的建筑层次')
const messages = ref<Message[]>([
  { id: 1, role: 'assistant', content: '我可以帮你优化提示词，让图片和视频生成更稳定。请把原始想法发给我。' },
  { id: 2, role: 'user', content: '帮我生成赛博城市海报的提示词。' }
])
let seq = 2
let cancel: (() => void) | null = null

// 模型下拉：数据源 GET /models?capability=text.chat，选中项传给 SSE 流式对话
const chatModels = ref<ModelItem[]>([])
const chatDefaultId = ref<string | null>(null)
const chatPrefId = ref<string | null>(null)
const chatModelId = ref<string | null>(null)

onMounted(async () => {
  try {
    const list = await getModelsCached('text.chat', true)
    chatModels.value = list.models
    chatDefaultId.value = list.defaultModelId
    const pref = await request<{ modelId: string | null }>({
      url: '/me/model-prefs?capability=text.chat'
    })
    chatPrefId.value = pref.modelId
  } catch { /* 未登录或网络异常时下拉为空，不影响对话 */ }
})

function onChatModelChange(id: string | null) {
  chatModelId.value = id
  request({
    url: '/me/model-prefs', method: 'PUT',
    data: { capability: 'text.chat', modelId: id }
  }).catch(() => {})
}

async function send() {
  const text = input.value.trim()
  if (!text || sending.value) return
  input.value = ''
  sending.value = true
  const userMsg: Message = { id: ++seq, role: 'user', content: text }
  // 必须是 reactive 对象：普通对象 push 进 ref 数组后，直接改其字段不会触发视图更新
  const aiMsg = reactive<Message>({ id: ++seq, role: 'assistant', content: '', streaming: true })
  messages.value.push(userMsg, aiMsg)
  try {
    await ensureToken()
    cancel = streamChat(
      { messages: [{ role: 'user', content: text }], modelId: chatModelId.value },
      {
        onDelta: (t) => { aiMsg.content += t },
        onDone: () => {
          aiMsg.streaming = false
          sending.value = false
          if (aiMsg.content) resultText.value = aiMsg.content
        },
        onError: () => {
          aiMsg.content = aiMsg.content || '连接失败，请稍后重试'
          aiMsg.streaming = false
          sending.value = false
        }
      }
    )
  } catch (e) {
    const expired = e instanceof ApiError && e.code === 'AUTH_REQUIRED'
    aiMsg.content = expired ? '登录已过期，请重新登录' : '连接失败，请稍后重试'
    aiMsg.streaming = false
    sending.value = false
  }
}

function copyResult() {
  uni.setClipboardData({ data: resultText.value, success: () => uni.showToast({ title: '已复制', icon: 'none' }) })
}
function useForImage() {
  uni.navigateTo({ url: '/pages/task/task?capability=image.text2img' })
}
function newChat() {
  cancel?.()
  messages.value = [{ id: ++seq, role: 'assistant', content: '新对话已开始，说说你想做什么？' }]
  uni.showToast({ title: '已新建对话', icon: 'none' })
}
function showHistory() {
  uni.showToast({ title: '历史记录', icon: 'none' })
}
</script>

<template>
  <view class="page-shell">
    <view class="nav">
      <text class="nav-title">AI 助手</text>
      <view class="nav-actions">
        <view class="nav-btn" @tap="showHistory">
          <Icon name="history" :size="17" /><text class="nav-btn-text">历史</text>
        </view>
        <view class="nav-btn" @tap="newChat">
          <Icon name="newchat" :size="17" /><text class="nav-btn-text">新建对话</text>
        </view>
      </view>
    </view>

    <!-- 模型下拉（硅基流动大模型） -->
    <view class="model-bar">
      <ModelDropdown
        :models="chatModels" :default-id="chatDefaultId" :initial-id="chatPrefId"
        capability="text.chat" :compact="true" @change="onChatModelChange"
      />
    </view>

    <!-- 角色切换 -->
    <view class="roles">
      <view v-for="r in roles" :key="r" class="role-wrap" @tap="role = r">
        <text class="chip" :class="{ active: role === r }">{{ r }}</text>
        <view v-if="role === r" class="role-dot" />
      </view>
    </view>

    <!-- 对话区 -->
    <view class="chat-body">
      <view v-for="m in messages" :key="m.id" class="bubble-row" :class="m.role">
        <view class="avatar-ai" v-if="m.role === 'assistant'"><text class="avatar-ai-text">AI</text></view>
        <view class="bubble" :class="m.role === 'user' ? 'bubble-user' : 'bubble-ai'">
          <text class="bubble-text">{{ m.content }}<text v-if="m.streaming" class="cursor">▍</text></text>
        </view>
        <view class="avatar-user" v-if="m.role === 'user'" />
      </view>

      <view class="dots"><view class="dot d1" /><view class="dot d2" /><view class="dot d3" /><view class="dot d4" /></view>

      <!-- 结果卡片 -->
      <view class="result card">
        <view class="row result-head">
          <view class="avatar-ai"><text class="avatar-ai-text">AI</text></view>
          <text class="result-title">优化结果</text>
        </view>
        <text class="result-text">{{ resultText }}</text>
        <view class="row result-actions">
          <view class="result-btn" @tap="copyResult"><Icon name="copy" :size="15" /><text>复制</text></view>
          <view class="result-btn" @tap="useForImage"><Icon name="image" :size="15" /><text>用于文生图</text></view>
        </view>
      </view>
    </view>

    <!-- 输入区 -->
    <view class="composer">
      <input class="composer-input" v-model="input" placeholder="输入问题或指令" placeholder-style="color:#7a8799" confirm-type="send" @confirm="send" />
      <view class="send-btn" @tap="send"><Icon name="send" :size="21" /></view>
    </view>

    <TabBar current="assistant" />
  </view>
</template>

<style scoped>
.nav-btn { display: flex; flex-direction: column; align-items: center; gap: 3px; }
.nav-btn-text { font-size: 10px; color: #a8b5c8; }
.model-bar { padding: 2px 0 12px; }
.roles { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 14px; }
.role-wrap { position: relative; display: flex; flex-direction: column; align-items: center; gap: 7px; }
.role-dot { width: 18px; height: 3px; border-radius: 3px; background: #2fe0a8; }

.chat-body { padding: 8px 0 12px; }
.bubble-row { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 16px; }
.bubble-row.user { justify-content: flex-end; }
.bubble { max-width: 76%; padding: 12px 14px; border-radius: 16px; }
.bubble-ai { background: rgba(30, 41, 62, .9); border-top-left-radius: 4px; }
.bubble-user { background: linear-gradient(120deg, #3ce6b4, #2fd0c2); border-top-right-radius: 4px; }
.bubble-text { font-size: 13px; line-height: 1.65; color: #e8f1f8; }
.bubble-user .bubble-text { color: #052a22; }
.cursor { color: #2fe0a8; }
.avatar-ai {
  width: 26px; height: 26px; border-radius: 50%; flex-shrink: 0;
  background: linear-gradient(140deg, #6a7cff, #9a5cff);
  display: flex; align-items: center; justify-content: center;
}
.avatar-ai-text { font-size: 10px; font-weight: 800; color: #fff; }
.avatar-user {
  width: 26px; height: 26px; border-radius: 50%; flex-shrink: 0;
  background: linear-gradient(140deg, #c39bff, #7d5cff);
}
.dots { display: flex; align-items: center; gap: 46px; padding: 4px 0 18px 22px; }
.dot { border-radius: 50%; }
.d1 { width: 9px; height: 9px; background: #4be9bc; }
.d2 { width: 13px; height: 13px; background: #3ee0ae; }
.d3 { width: 7px; height: 7px; background: #4b7bff; margin-left: 26px; }
.d4 { width: 11px; height: 11px; background: #3d6ae8; border-radius: 4px; }

.result { padding: 16px; background: rgba(25, 34, 53, .85); }
.result-head { gap: 8px; margin-bottom: 12px; }
.result-title { font-size: 14px; font-weight: 600; }
.result-text { font-size: 13.5px; line-height: 1.8; color: #dbe5f0; display: block; }
.result-actions { gap: 10px; margin-top: 16px; }
.result-btn {
  display: flex; align-items: center; gap: 6px; padding: 7px 13px;
  border: 1px solid rgba(255, 255, 255, .14); border-radius: 999px;
  font-size: 11.5px; color: #c6d2e0;
}
.composer {
  position: fixed; left: 16px; right: 16px; bottom: 76px; z-index: 90;
  height: 54px; border-radius: 999px; display: flex; align-items: center;
  padding: 0 8px 0 18px; gap: 10px;
  background: rgba(26, 35, 54, .96); border: 1px solid rgba(80, 120, 200, .35);
  box-shadow: 0 6px 24px rgba(0, 0, 0, .35);
}
.composer-input { flex: 1; font-size: 13px; height: 50px; }
.send-btn {
  width: 40px; height: 40px; border-radius: 50%; flex-shrink: 0;
  background: linear-gradient(140deg, #3ce9b4, #1fb8c9);
  display: flex; align-items: center; justify-content: center;
}
</style>
