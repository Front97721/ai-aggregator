<template>
  <view class="page-shell task-page">
    <view class="task-nav">
      <view class="back-btn" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="task-nav-title">{{ capName }}</text>
    </view>

    <ModelDropdown
      :models="models" :default-id="defaultId" :initial-id="prefId"
      :capability="capability" @change="onModelChange"
    />

    <!-- 1. 提交 -->
    <view v-if="step === 'submit'" class="section">
      <!-- 上传区：图生图/扩图/抠图/图生视频/自动字幕/PDF 问答 -->
      <view v-if="fileKind" class="upload-box" @tap="chooseFile">
        <template v-if="filePreview">
          <image v-if="fileKind === 'image'" :src="filePreview" class="upload-preview" mode="aspectFill" />
          <view v-else class="upload-file">
            <Icon :name="fileKind === 'pdf' ? 'file' : 'mic'" :size="24" />
            <text class="upload-name">{{ fileName || '已选择文件' }}</text>
          </view>
          <text class="upload-change">重新选择</text>
        </template>
        <template v-else>
          <Icon name="upload" :size="26" />
          <text class="upload-hint">{{ uploadHint }}</text>
        </template>
      </view>

      <!-- 文本输入 -->
      <textarea
        v-if="needsPrompt"
        v-model="prompt"
        class="input"
        :placeholder="promptPlaceholder"
        :maxlength="4000"
      />

      <!-- PDF 问答：问题输入 -->
      <textarea
        v-if="capability === 'document.pdf_qa'"
        v-model="question"
        class="input"
        placeholder="针对这份 PDF 提一个问题，例如：这份文档的核心结论是什么？"
        :maxlength="1000"
      />

      <!-- 配音音色 -->
      <view v-if="capability === 'audio.tts'" class="opts">
        <text class="opts-label">音色</text>
        <view class="opts-row">
          <text
            v-for="v in voices" :key="v.value"
            class="chip" :class="{ active: voice === v.value }"
            @tap="voice = v.value"
          >{{ v.label }}</text>
        </view>
      </view>

      <!-- 文案改写风格 -->
      <view v-if="capability === 'text.rewrite'" class="opts">
        <text class="opts-label">改写风格</text>
        <view class="opts-row">
          <text
            v-for="s in styles" :key="s"
            class="chip" :class="{ active: style === s }"
            @tap="style = s"
          >{{ s }}</text>
        </view>
      </view>

      <!-- 视频参数 -->
      <view v-if="capability.startsWith('video.') && capability !== 'video.subtitle'" class="opts">
        <text class="opts-label">时长</text>
        <view class="opts-row">
          <text
            v-for="d in [5, 10]" :key="d"
            class="chip" :class="{ active: duration === d }"
            @tap="duration = d"
          >{{ d }} 秒</text>
        </view>
      </view>

      <button class="primary" :loading="submitting" @tap="submit">开始生成</button>
      <text v-if="capability.startsWith('video.')" class="hint">视频生成通常需要 1-5 分钟，可离开页面稍后在素材中查看</text>
    </view>

    <!-- 2. 进度 -->
    <view v-else-if="step === 'progress'" class="section center">
      <view class="progress-ring" />
      <text class="status">{{ statusText }}</text>
      <text class="hint">已等待 {{ elapsed }} 秒，请勿关闭页面</text>
    </view>

    <!-- 3. 结果 -->
    <view v-else class="section">
      <text v-if="resultText" class="result-text" selectable>{{ resultText }}</text>
      <image
        v-for="url in resultImages" :key="url" :src="url" class="result-img" mode="widthFix"
        @tap="preview(url)"
      />
      <video v-if="resultVideo" :src="resultVideo" class="result-video" controls />
      <view v-if="resultAudio" class="audio-box">
        <Icon name="mic" :size="20" />
        <text class="audio-name">配音已生成，点击播放</text>
        <video :src="resultAudio" class="audio-player" controls />
      </view>
      <view class="result-actions">
        <view v-if="resultText" class="result-btn" @tap="copyText"><Icon name="copy" :size="15" /><text>复制</text></view>
        <view v-if="resultText" class="result-btn" @tap="favoritePrompt"><Icon name="star" :size="15" /><text>收藏提示词</text></view>
      </view>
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
import { uploadFile, addPromptFavorite } from '../../api/app'
import { CAPABILITIES } from '../../data/capabilities'
import type { ModelItem, TaskView, CreateTaskResult } from '../../api/types'
import { pollTask } from '../../utils/poller'

const capability = ref('image.text2img')
const models = ref<ModelItem[]>([])
const defaultId = ref<string | null>(null)
const prefId = ref<string | null>(null)
const selectedModel = ref<string | null>(null)
const prompt = ref('')
const question = ref('')
const style = ref('更专业')
const voice = ref('FunAudioLLM/CosyVoice2-0.5B:alex')
const duration = ref(5)
const step = ref<'submit' | 'progress' | 'result'>('submit')
const submitting = ref(false)
const taskId = ref('')
const statusText = ref('排队中…')
const resultText = ref('')
const resultFiles = ref<string[]>([])
const usedModelName = ref('')
const elapsed = ref(0)
const startedAt = ref(0)
const fileKey = ref('')
const filePreview = ref('')
const fileName = ref('')
let poller: { stop: () => void } | null = null
let timer: ReturnType<typeof setInterval> | null = null

const styles = ['更专业', '更口语', '更精简', '更有感染力']
const voices = [
  { label: '男声·沉稳', value: 'FunAudioLLM/CosyVoice2-0.5B:alex' },
  { label: '女声·亲和', value: 'FunAudioLLM/CosyVoice2-0.5B:anna' },
  { label: '男声·活力', value: 'FunAudioLLM/CosyVoice2-0.5B:david' },
  { label: '女声·温柔', value: 'FunAudioLLM/CosyVoice2-0.5B:bella' }
]

const capName = computed(() => CAPABILITIES.find((c) => c.id === capability.value)?.name || '创作')
const fileKind = computed<'image' | 'audio' | 'pdf' | ''>(() => {
  if (['image.img2img', 'image.outpaint', 'image.matte', 'video.img2video'].includes(capability.value)) return 'image'
  if (capability.value === 'video.subtitle') return 'audio'
  if (capability.value === 'document.pdf_qa') return 'pdf'
  return ''
})
const needsPrompt = computed(() => !['video.subtitle', 'document.pdf_qa'].includes(capability.value))
const promptPlaceholder = computed(() => {
  const map: Record<string, string> = {
    'image.text2img': '描述你想生成的画面，例如：赛博朋克风格的城市夜景，霓虹灯反射在雨后的街道上',
    'image.img2img': '描述希望如何改造这张图，例如：把背景换成海边日落，保持人物不变',
    'image.outpaint': '描述需要扩展出的画面内容，例如：向四周延展为宽阔的雪山全景',
    'image.matte': '可选：描述要保留的主体，例如：保留人物，背景纯白',
    'video.text2video': '描述视频画面与动作，例如：一只猫在草地上奔跑，阳光明媚，镜头缓慢推进',
    'video.img2video': '描述画面如何动起来，例如：人物缓缓转头微笑，镜头缓慢推进',
    'audio.tts': '输入要配音的文字，支持长段落',
    'text.prompt': '输入你的想法，例如：一只穿着宇航服的猫站在月球上',
    'text.rewrite': '粘贴需要改写的原文',
    'text.summary': '粘贴需要总结的长文',
    'code.helper': '描述你的编码需求，例如：用 Python 实现一个带重试的 HTTP 下载器',
    'code.bugfix': '粘贴报错信息或代码，说明期望行为',
    'code.sql': '用自然语言描述查询需求，例如：统计近 7 天每个渠道的订单数和金额'
  }
  return map[capability.value] || '请输入内容…'
})
const uploadHint = computed(() => {
  if (fileKind.value === 'image') return '点击上传参考图片（JPG / PNG）'
  if (fileKind.value === 'audio') return '点击上传音频文件（MP3 / WAV / M4A）'
  return '点击上传 PDF 文档'
})
const resultImages = computed(() => (capability.value.startsWith('image.') ? resultFiles.value : []))
const resultVideo = computed(() => (capability.value.startsWith('video.') && capability.value !== 'video.subtitle' ? resultFiles.value[0] || '' : ''))
const resultAudio = computed(() => (capability.value === 'audio.tts' ? resultFiles.value[0] || '' : ''))

function goBack() { uni.navigateBack() }

onLoad((options) => {
  if (options?.capability) capability.value = options.capability as string
  if (options?.prompt) prompt.value = decodeURIComponent(options.prompt as string)
  loadModels()
  loadPref()
})

onUnload(() => { poller?.stop(); stopTimer() })

async function loadModels() {
  try {
    const list = await getModelsCached(capability.value, true)
    models.value = list.models
    defaultId.value = list.defaultModelId
  } catch { /* 未登录或网络异常由 request 统一处理 */ }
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
  request({ url: '/me/model-prefs', method: 'PUT', data: { capability: capability.value, modelId: id } }).catch(() => {})
}

function chooseFile() {
  if (fileKind.value === 'image') {
    uni.chooseImage({
      count: 1,
      success: (res) => uploadPicked(res.tempFilePaths[0], '')
    })
    return
  }
  const ext = fileKind.value === 'pdf' ? ['.pdf'] : ['.mp3', '.wav', '.m4a', '.mp4']
  if (typeof (uni as any).chooseFile === 'function') {
    (uni as any).chooseFile({
      count: 1,
      extension: ext,
      success: (res: { tempFilePaths: string[] }) => uploadPicked(res.tempFilePaths[0], '')
    })
    return
  }
  uni.showToast({ icon: 'none', title: '请使用 H5 端选择文件' })
}

async function uploadPicked(path: string, name: string) {
  uni.showLoading({ title: '上传中…' })
  try {
    const up = await uploadFile(path)
    fileKey.value = up.fileKey
    filePreview.value = up.url
    fileName.value = name || path.split('/').pop() || ''
  } catch (e) {
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '上传失败' })
  } finally {
    uni.hideLoading()
  }
}

function stopTimer() {
  if (timer) { clearInterval(timer); timer = null }
}

async function submit() {
  if (fileKind.value && !fileKey.value) {
    uni.showToast({ icon: 'none', title: uploadHint.value })
    return
  }
  if (needsPrompt.value && capability.value !== 'image.matte' && !prompt.value.trim()) {
    uni.showToast({ icon: 'none', title: '请输入内容' })
    return
  }
  if (capability.value === 'document.pdf_qa' && !question.value.trim()) {
    uni.showToast({ icon: 'none', title: '请输入你的问题' })
    return
  }
  submitting.value = true
  try {
    const params: Record<string, unknown> = {}
    if (capability.value === 'text.rewrite') params.style = style.value
    if (capability.value === 'audio.tts') params.voice = voice.value
    if (capability.value.startsWith('video.') && capability.value !== 'video.subtitle') {
      params.duration = duration.value
      params.resolution = '768p'
      params.ratio = '16:9'
    }
    const input: Record<string, unknown> = { prompt: prompt.value, params }
    if (fileKey.value) input.fileKey = fileKey.value
    if (capability.value === 'document.pdf_qa') input.question = question.value

    const result = await request<CreateTaskResult>({
      url: '/tasks', method: 'POST',
      data: { capability: capability.value, modelId: selectedModel.value, input, async: true }
    })
    taskId.value = result.taskId
    usedModelName.value = models.value.find((m) => m.id === result.modelId)?.displayName || '默认模型'
    step.value = 'progress'
    statusText.value = '排队中…'
    startedAt.value = Date.now()
    elapsed.value = 0
    stopTimer()
    timer = setInterval(() => { elapsed.value = Math.floor((Date.now() - startedAt.value) / 1000) }, 1000)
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
        stopTimer()
      } else if (task.status === 'failed' || task.status === 'rejected') {
        uni.showToast({ icon: 'none', title: task.errorCode || '生成失败' })
        step.value = 'submit'
        stopTimer()
      }
    },
    (task) => ['succeeded', 'failed', 'rejected'].includes(task.status)
  )
}

function reset() {
  step.value = 'submit'
  resultText.value = ''
  resultFiles.value = []
}

function preview(url: string) { uni.previewImage({ urls: [url], current: url }) }

function copyText() {
  uni.setClipboardData({ data: resultText.value, success: () => uni.showToast({ icon: 'none', title: '已复制' }) })
}

async function favoritePrompt() {
  try {
    await addPromptFavorite(resultText.value, capName.value)
    uni.showToast({ icon: 'none', title: '已收藏到「提示词收藏」' })
  } catch {
    uni.showToast({ icon: 'none', title: '收藏失败' })
  }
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
.upload-box {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px;
  min-height: 120px; margin-bottom: 14px; padding: 12px; box-sizing: border-box;
  border: 1px dashed rgba(120, 170, 210, .45); border-radius: 14px;
  background: rgba(47, 224, 168, .04);
}
.upload-preview { width: 100%; height: 180px; border-radius: 10px; }
.upload-file { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.upload-name { font-size: 12px; color: #c6d2e0; }
.upload-hint { font-size: 12px; color: #8b97ab; }
.upload-change { font-size: 11px; color: #2fe0a8; }
.input {
  width: 100%; min-height: 110px; padding: 12px; font-size: 14px; box-sizing: border-box;
  background: rgba(255, 255, 255, .05); border: 1px solid rgba(255, 255, 255, .1);
  border-radius: 12px; color: #eef3f8; margin-top: 10px;
}
.opts { margin-top: 14px; }
.opts-label { font-size: 12px; color: #8b97ab; }
.opts-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.primary {
  margin-top: 16px; height: 44px; line-height: 44px; border-radius: 999px;
  background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b; font-weight: 700;
}
.hint { font-size: 12px; color: #8b97ab; margin-top: 10px; display: block; text-align: center; }
.progress-ring {
  width: 46px; height: 46px; margin: 0 auto 16px; border-radius: 50%;
  border: 3px solid rgba(47, 224, 168, .25); border-top-color: #2fe0a8;
  animation: spin 1s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
.status { font-size: 16px; display: block; }
.result-text { font-size: 14px; line-height: 1.75; display: block; white-space: pre-wrap; }
.result-img { width: 100%; border-radius: 10px; margin-top: 10px; }
.result-video { width: 100%; height: 220px; border-radius: 10px; margin-top: 10px; }
.audio-box { margin-top: 12px; padding: 12px; border-radius: 12px; background: rgba(255,255,255,.05); }
.audio-name { font-size: 12px; color: #c6d2e0; margin-left: 8px; }
.audio-player { width: 100%; height: 46px; margin-top: 8px; }
.result-actions { display: flex; gap: 10px; margin-top: 14px; }
.result-btn { display: flex; align-items: center; gap: 6px; padding: 7px 13px; border: 1px solid rgba(255,255,255,.14); border-radius: 999px; font-size: 11.5px; color: #c6d2e0; }
.model-tag { font-size: 12px; color: #8b97ab; margin: 14px 0; display: block; }
</style>
