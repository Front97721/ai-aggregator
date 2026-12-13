<template>
  <view class="page-shell task-page">
    <view class="task-nav">
      <view class="back-btn" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="task-nav-title">创作</text>
    </view>
    <ModelDropdown
      :models="models" :default-id="defaultId" :initial-id="prefId"
      :capability="capability" @change="onModelChange"
    />

    <!-- 1. 提交 -->
    <view v-if="step === 'submit'" class="section">
      <textarea
        v-if="needsPrompt"
        v-model="prompt"
        class="input"
        placeholder="输入提示词或主题…"
        :maxlength="1000"
      />
      <button class="primary" :loading="submitting" @tap="submit">开始生成</button>
    </view>

    <!-- 2. 进度 -->
    <view v-else-if="step === 'progress'" class="section center">
      <text class="status">{{ statusText }}</text>
      <text class="hint">生成中，可稍后查看任务中心</text>
    </view>

    <!-- 3. 结果 -->
    <view v-else class="section">
      <text v-if="resultText" class="result-text">{{ resultText }}</text>
      <image v-for="url in resultFiles" :key="url" :src="url" class="result-img" mode="widthFix" />
      <view class="model-tag">本次使用：{{ usedModelName }}</view>
      <button class="primary" @tap="reset">再次生成</button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onUnload } from '@dcloudio/uni-app'
import ModelDropdown from '../../components/ModelDropdown.vue'
import Icon from '../../components/Icon.vue'
import { getModelsCached, request, ApiError } from '../../api/request'
import type { ModelItem, TaskView, CreateTaskResult } from '../../api/types'
import { pollTask } from '../../utils/poller'

const capability = ref('image.text2img')
const models = ref<ModelItem[]>([])
const defaultId = ref<string | null>(null)
const prefId = ref<string | null>(null)
const selectedModel = ref<string | null>(null)
const prompt = ref('')
const step = ref<'submit' | 'progress' | 'result'>('submit')
const submitting = ref(false)
const taskId = ref('')
const statusText = ref('排队中…')
const resultText = ref('')
const resultFiles = ref<string[]>([])
const usedModelName = ref('')
let poller: { stop: () => void } | null = null

const needsPrompt = computed(() => capability.value !== 'audio.asr')

function goBack() { uni.navigateBack() }

onLoad((options) => {
  if (options?.capability) capability.value = options.capability as string
  loadModels()
  loadPref()
})

onUnload(() => poller?.stop())

async function loadModels() {
  const list = await getModelsCached(capability.value)
  models.value = list.models
  defaultId.value = list.defaultModelId
}

async function loadPref() {
  try {
    const pref = await request<{ modelId: string | null }>({
      url: `/me/model-prefs?capability=${capability.value}`
    })
    prefId.value = pref.modelId
  } catch { /* 无偏好则用默认 */ }
}

function onModelChange(id: string | null) {
  selectedModel.value = id
  // 切换后本地缓存偏好并异步持久化（7.2）
  request({ url: '/me/model-prefs', method: 'PUT', data: { capability: capability.value, modelId: id } }).catch(() => {})
}

async function submit() {
  if (needsPrompt.value && !prompt.value.trim()) {
    uni.showToast({ icon: 'none', title: '请输入内容' })
    return
  }
  submitting.value = true
  try {
    const input: Record<string, unknown> = capability.value === 'audio.asr'
      ? { fileKey: 'uploads/demo.mp3', language: 'zh' }
      : { prompt: prompt.value }
    const result = await request<CreateTaskResult>({
      url: '/tasks',
      method: 'POST',
      data: {
        capability: capability.value,
        modelId: selectedModel.value,
        input,
        async: true
      }
    })
    taskId.value = result.taskId
    usedModelName.value = models.value.find((m) => m.id === result.modelId)?.displayName || '默认模型'
    step.value = 'progress'
    startPolling()
  } catch (e) {
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '提交失败' })
  } finally {
    submitting.value = false
  }
}

function startPolling() {
  poller = pollTask(
    taskId.value,
    (task: TaskView) => {
      statusText.value = {
        queued: '排队中…', running: '生成中…',
        succeeded: '完成', failed: '失败', rejected: '未通过审核'
      }[task.status] || task.status
      if (task.status === 'succeeded') {
        resultText.value = task.output?.text || ''
        resultFiles.value = task.output?.files || []
        step.value = 'result'
      } else if (task.status === 'failed' || task.status === 'rejected') {
        uni.showToast({ icon: 'none', title: task.errorCode || '生成失败' })
        step.value = 'submit'
      }
    },
    (task) => ['succeeded', 'failed', 'rejected'].includes(task.status)
  )
}

function reset() {
  step.value = 'submit'
  prompt.value = ''
  resultText.value = ''
  resultFiles.value = []
}
</script>

<style scoped>
.task-page { padding-top: 4px; }
.task-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back-btn { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.task-nav-title { font-size: 17px; font-weight: 600; }
.section {
  padding: 16px; margin-top: 14px;
  background: rgba(23, 31, 47, .82);
  border: 1px solid rgba(255, 255, 255, .08); border-radius: 18px;
}
.center { text-align: center; padding: 44px 12px; }
.input {
  width: 100%; min-height: 110px; padding: 12px; font-size: 14px; box-sizing: border-box;
  background: rgba(255, 255, 255, .05); border: 1px solid rgba(255, 255, 255, .1);
  border-radius: 12px; color: #eef3f8;
}
.primary {
  margin-top: 16px; height: 44px; line-height: 44px; border-radius: 999px;
  background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b; font-weight: 700;
}
.status { font-size: 16px; display: block; }
.hint { font-size: 12px; color: #8b97ab; margin-top: 8px; display: block; }
.result-text { font-size: 14px; line-height: 1.7; display: block; }
.result-img { width: 100%; border-radius: 10px; margin-top: 10px; }
.model-tag { font-size: 12px; color: #8b97ab; margin: 14px 0; display: block; }
</style>
