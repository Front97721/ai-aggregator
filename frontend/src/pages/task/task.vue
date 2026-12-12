<template>
  <view class="task-page">
    <ModelSelector :models="models" :default-id="defaultId" :initial-id="prefId" @change="onModelChange" />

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
import ModelSelector from '../../components/ModelSelector.vue'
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
.task-page { padding: 12px; }
.section { padding: 12px; background: #fff; border-radius: 12px; }
.center { text-align: center; padding: 40px 12px; }
.input { width: 100%; min-height: 100px; padding: 10px; font-size: 14px; box-sizing: border-box; }
.primary { margin-top: 14px; background: #1677ff; color: #fff; border-radius: 8px; }
.status { font-size: 16px; display: block; }
.hint { font-size: 12px; color: #999; margin-top: 8px; display: block; }
.result-text { font-size: 14px; line-height: 1.7; display: block; }
.result-img { width: 100%; border-radius: 8px; margin-top: 10px; }
.model-tag { font-size: 12px; color: #888; margin: 12px 0; }
</style>
