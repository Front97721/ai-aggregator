<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'
import ModelDropdown from '../../components/ModelDropdown.vue'
import { ApiError, ensureToken, getModelsCached, request } from '../../api/request'
import { addPromptFavorite, appendMessage, createConversation, deleteConversation, getConversation, listConversations } from '../../api/app'
import type { ConversationItem, ModelItem } from '../../api/types'
import { streamChat } from '../../utils/stream'

interface Message { id: number; role: 'user' | 'assistant'; content: string; streaming?: boolean }

const roles = ['文案创作', '提示词优化', '问答学习', '编程助手']
const role = ref('提示词优化')
const input = ref('')
const sending = ref(false)
const resultText = ref('')
const messages = ref<Message[]>([
  { id: 1, role: 'assistant', content: '你好，我是 AI 助手。选择模型后直接提问，我会调用真实大模型回答。' }
])
let seq = 2
let cancel: (() => void) | null = null
let convId: number | null = null

const ROLE_PROMPTS: Record<string, string> = {
  文案创作: '你是资深文案策划，擅长把想法写成有传播力的文案，输出可直接使用的成稿。',
  提示词优化: '你是 AI 绘画提示词工程师，把用户描述优化成结构完整、细节丰富、可直接用于文生图模型的中文提示词，只输出提示词正文。',
  问答学习: '你是耐心的学习导师，先给结论，再用清晰的步骤解释原理，必要时举例。',
  编程助手: '你是资深软件工程师，给出可运行代码与关键说明，代码使用 Markdown 代码块。'
}

// 模型下拉：数据源 GET /models?capability=text.chat，选中项传给 SSE 流式对话
const chatModels = ref<ModelItem[]>([])
const chatDefaultId = ref<string | null>(null)
const chatPrefId = ref<string | null>(null)
const chatModelId = ref<string | null>(null)

const showHistory = ref(false)
const conversations = ref<ConversationItem[]>([])
const historyLoading = ref(false)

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
  loadConversations()
})

async function loadConversations() {
  historyLoading.value = true
  try { conversations.value = await listConversations() } catch { /* ignore */ } finally { historyLoading.value = false }
}

function onChatModelChange(id: string | null) {
  chatModelId.value = id
  request({
    url: '/me/model-prefs', method: 'PUT',
    data: { capability: 'text.chat', modelId: id }
  }).catch(() => {})
}

async function ensureConversation(title: string): Promise<number | null> {
  if (convId) return convId
  try {
    const conv = await createConversation({ title: title.slice(0, 24), modelId: chatModelId.value })
    convId = conv.id
    await loadConversations()
    return convId
  } catch {
    return null
  }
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

  const cid = await ensureConversation(text)
  if (cid) { appendMessage(cid, { role: 'user', content: text, modelId: chatModelId.value }).catch(() => {}) }

  // 携带最近上下文 + 角色系统提示词，让真实模型按所选角色作答
  const history = messages.value
    .filter((m) => m.id !== aiMsg.id && m.content)
    .slice(-10)
    .map((m) => ({ role: m.role, content: m.content }))
  const payloadMessages = [
    { role: 'system', content: ROLE_PROMPTS[role.value] || ROLE_PROMPTS['问答学习'] },
    ...history
  ]

  try {
    await ensureToken()
    cancel = streamChat(
      { messages: payloadMessages, modelId: chatModelId.value },
      {
        onDelta: (t) => { aiMsg.content += t },
        onDone: () => {
          aiMsg.streaming = false
          sending.value = false
          if (aiMsg.content) {
            resultText.value = aiMsg.content
            if (cid) appendMessage(cid, { role: 'assistant', content: aiMsg.content, modelId: chatModelId.value }).catch(() => {})
            loadConversations()
          }
        },
        onError: (err: Error) => {
          aiMsg.content = err.message || '调用失败，请稍后重试'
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
async function savePrompt() {
  if (!resultText.value) return
  try {
    await addPromptFavorite(resultText.value, role.value)
    uni.showToast({ title: '已收藏提示词', icon: 'none' })
  } catch {
    uni.showToast({ title: '收藏失败', icon: 'none' })
  }
}
function useForImage() {
  uni.navigateTo({ url: '/pages/task/task?capability=image.text2img&prompt=' + encodeURIComponent(resultText.value || '') })
}
function newChat() {
  cancel?.()
  convId = null
  resultText.value = ''
  messages.value = [{ id: ++seq, role: 'assistant', content: '新对话已开始，说说你想做什么？' }]
  showHistory.value = false
  uni.showToast({ title: '已新建对话', icon: 'none' })
}

async function openHistory() {
  showHistory.value = true
  await loadConversations()
}

async function loadConversation(item: ConversationItem) {
  try {
    const detail = await getConversation(item.id)
    convId = detail.id
    messages.value = detail.messages.map((m) => ({
      id: m.id, role: m.role, content: m.content
    }))
    if (!messages.value.length) {
      messages.value = [{ id: ++seq, role: 'assistant', content: '继续你的对话吧' }]
    }
    const lastAi = [...detail.messages].reverse().find((m) => m.role === 'assistant')
    resultText.value = lastAi?.content || ''
    showHistory.value = false
    loadConversations()
  } catch {
    uni.showToast({ title: '会话加载失败', icon: 'none' })
  }
}

function removeConversation(item: ConversationItem) {
  uni.showModal({
    title: '删除会话', content: '删除后不可恢复，确定删除？', confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteConversation(item.id)
        if (convId === item.id) newChat()
        await loadConversations()
      } catch { uni.showToast({ title: '删除失败', icon: 'none' }) }
    }
  })
}
</script>

<template>
  <view class="page-shell assistant-page">
    <view class="nav">
      <text class="nav-title">AI 助手</text>
      <view class="nav-actions">
        <view class="nav-btn" @tap="openHistory">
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
          <text class="bubble-text" selectable>{{ m.content }}<text v-if="m.streaming" class="cursor">▍</text></text>
        </view>
        <view class="avatar-user" v-if="m.role === 'user'" />
      </view>

      <view class="dots"><view class="dot d1" /><view class="dot d2" /><view class="dot d3" /><view class="dot d4" /></view>

      <!-- 结果卡片 -->
      <view v-if="resultText" class="result card">
        <view class="row result-head">
          <view class="avatar-ai"><text class="avatar-ai-text">AI</text></view>
          <text class="result-title">{{ role }}结果</text>
        </view>
        <text class="result-text" selectable>{{ resultText }}</text>
        <view class="row result-actions">
          <view class="result-btn" @tap="copyResult"><Icon name="copy" :size="15" /><text>复制</text></view>
          <view class="result-btn" @tap="savePrompt"><Icon name="star" :size="15" /><text>收藏提示词</text></view>
          <view class="result-btn" @tap="useForImage"><Icon name="image" :size="15" /><text>用于文生图</text></view>
        </view>
      </view>
    </view>

    <!-- 输入区 -->
    <view class="composer">
      <input class="composer-input" v-model="input" placeholder="输入问题或指令" placeholder-style="color:#7a8799" confirm-type="send" @confirm="send" />
      <view class="send-btn" @tap="send"><Icon name="send" :size="21" /></view>
    </view>

    <!-- 历史会话 -->
    <view v-if="showHistory" class="mask" @tap="showHistory = false" />
    <view v-if="showHistory" class="history-panel">
      <view class="between history-head">
        <text class="history-title">历史对话</text>
        <text class="history-close" @tap="showHistory = false">关闭</text>
      </view>
      <text v-if="historyLoading" class="muted">加载中…</text>
      <text v-else-if="!conversations.length" class="muted">暂无历史会话，发送一条消息即可自动保存</text>
      <scroll-view v-else scroll-y class="history-list">
        <view v-for="c in conversations" :key="c.id" class="history-item" @tap="loadConversation(c)">
          <view class="history-info">
            <text class="history-name">{{ c.title }}</text>
            <text class="history-time">{{ c.updatedAt ? c.updatedAt.replace('T', ' ').slice(0, 16) : '' }}</text>
          </view>
          <text class="history-del" @tap.stop="removeConversation(c)">删除</text>
        </view>
      </scroll-view>
    </view>

    <TabBar current="assistant" />
  </view>
</template>

<style scoped>
/* 底部固定输入条（76px 起，高 54px）与 tab 栏都是 fixed，需为页面留出等高的空白，
   否则滚动到底时最后一条消息 / 结果卡按钮会被输入条压住 */
.assistant-page { padding-bottom: calc(146px + env(safe-area-inset-bottom, 0px)); }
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
.bubble-text { font-size: 13px; line-height: 1.65; color: #e8f1f8; white-space: pre-wrap; }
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
.result-text { font-size: 13.5px; line-height: 1.8; color: #dbe5f0; display: block; white-space: pre-wrap; }
.result-actions { gap: 10px; margin-top: 16px; flex-wrap: wrap; }
.result-btn {
  display: flex; align-items: center; gap: 6px; padding: 7px 13px;
  border: 1px solid rgba(255, 255, 255, .14); border-radius: 999px;
  font-size: 11.5px; color: #c6d2e0;
}
.composer {
  position: fixed; left: 16px; right: 16px;
  bottom: calc(76px + env(safe-area-inset-bottom, 0px)); z-index: 90;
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

.mask { position: fixed; inset: 0; z-index: 200; background: rgba(4, 8, 15, .55); }
.history-panel {
  position: fixed; left: 16px; right: 16px; top: 96px; z-index: 210;
  max-height: 62vh; padding: 16px; box-sizing: border-box;
  background: #1b2333; border: 1px solid rgba(255, 255, 255, .12);
  border-radius: 18px; box-shadow: 0 20px 60px rgba(0, 0, 0, .55);
}
.history-head { margin-bottom: 12px; }
.history-title { font-size: 15px; font-weight: 700; }
.history-close { font-size: 12px; color: #8b97ab; }
.history-list { max-height: 44vh; }
.history-item {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 12px 4px; border-bottom: 1px solid rgba(255,255,255,.06);
}
.history-info { display: flex; flex-direction: column; gap: 4px; flex: 1; min-width: 0; }
.history-name { font-size: 13px; color: #eef3f8; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.history-time { font-size: 10px; color: #8b97ab; }
.history-del { font-size: 11px; color: #ff8a8a; flex-shrink: 0; }
</style>
