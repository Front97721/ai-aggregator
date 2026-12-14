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

      <!-- 文生图数量 -->
      <view v-if="capability === 'image.text2img'" class="opts">
        <text class="opts-label">生成数量</text>
        <view class="opts-row">
          <text
            v-for="n in [1, 2, 3, 4]" :key="n"
            class="chip" :class="{ active: imageCount === n }"
            @tap="imageCount = n"
          >{{ n }} 张</text>
        </view>
        <text class="hint">按张数扣减额度，一次最多 4 张</text>
      </view>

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

      <!-- 旅游推荐：天数 / 预算 / 偏好 -->
      <view v-if="capability === 'text.travel'" class="opts">
        <text class="opts-label">行程天数</text>
        <view class="opts-row">
          <text
            v-for="d in travelDayOptions" :key="d"
            class="chip" :class="{ active: travelDays === d }"
            @tap="travelDays = d"
          >{{ d }}</text>
        </view>
        <text class="opts-label">预算档位</text>
        <view class="opts-row">
          <text
            v-for="b in travelBudgetOptions" :key="b"
            class="chip" :class="{ active: travelBudget === b }"
            @tap="travelBudget = b"
          >{{ b }}</text>
        </view>
        <text class="opts-label">偏好（可多选）</text>
        <view class="opts-row">
          <text
            v-for="p in travelPrefOptions" :key="p"
            class="chip" :class="{ active: travelPrefs.includes(p) }"
            @tap="toggleTravelPref(p)"
          >{{ p }}</text>
        </view>
        <text class="hint">所选条件会附加到提示词，让行程更贴合你的需求</text>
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

      <button class="primary" :disabled="submitting" :class="{ disabled: submitting }" @tap="submit">
        {{ submitting ? '提交中…' : '开始生成' }}
      </button>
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
      <!-- 保留本次上传的图片，方便核对，也不会让用户以为图片丢了 -->
      <view v-if="filePreview && fileKind === 'image'" class="result-source" @tap="previewSource">
        <image :src="filePreview" class="result-source-img" mode="aspectFill" />
        <text class="result-source-tag">本次上传的图片 · 点击查看</text>
      </view>
      <view v-if="resultText" class="result-md">
        <rich-text :nodes="resultHtml" />
      </view>
      <text v-if="resultImages.length" class="result-count">共生成 {{ resultImages.length }} 张图片</text>
      <view v-if="resultImages.length" class="image-carousel">
        <view class="carousel-stage">
          <swiper
            class="image-swiper" :current="activeImage" :circular="true"
            :indicator-dots="false" @change="onSwipe"
          >
            <swiper-item v-for="(url, i) in resultImages" :key="url">
              <image :src="url" class="carousel-img" mode="aspectFit" @tap="previewAt(i)" />
            </swiper-item>
          </swiper>
          <view v-if="resultImages.length > 1" class="carousel-arrow left" @tap.stop="prevImage">
            <Icon name="chevron" :size="18" />
          </view>
          <view v-if="resultImages.length > 1" class="carousel-arrow right" @tap.stop="nextImage">
            <Icon name="chevron" :size="18" />
          </view>
        </view>
        <view class="carousel-meta">
          <text class="carousel-index">{{ activeImage + 1 }} / {{ resultImages.length }}</text>
          <text class="carousel-hint">左右滑动查看</text>
        </view>
        <view class="carousel-actions">
          <view class="result-btn" :class="{ disabled: downloading }" @tap="downloadImage(activeImage)">
            <Icon name="upload" :size="15" class="download-icon" /><text>{{ downloading ? '下载中…' : '下载本张' }}</text>
          </view>
          <view v-if="resultImages.length > 1" class="result-btn" :class="{ disabled: downloading }" @tap="downloadAllImages">
            <Icon name="upload" :size="15" class="download-icon" /><text>下载全部</text>
          </view>
        </view>
      </view>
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
      <button v-if="fileKind === 'image'" class="secondary" @tap="continueShoot">继续拍下一张</button>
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
import { renderMarkdown } from '../../utils/markdown'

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
const imageCount = ref(3)
const step = ref<'submit' | 'progress' | 'result'>('submit')
const submitting = ref(false)
const downloading = ref(false)
const taskId = ref('')
const statusText = ref('排队中…')
const resultText = ref('')
const resultFiles = ref<string[]>([])
const activeImage = ref(0)
const usedModelName = ref('')
const elapsed = ref(0)
const startedAt = ref(0)
const fileKey = ref('')
const filePreview = ref('')
const fileName = ref('')
let poller: { stop: () => void } | null = null
let timer: ReturnType<typeof setInterval> | null = null

const styles = ['更专业', '更口语', '更精简', '更有感染力']
const travelDays = ref('3天2晚')
const travelBudget = ref('舒适')
const travelPrefs = ref<string[]>(['美食', '人文'])
const travelDayOptions = ['2天1晚', '3天2晚', '5天4晚', '7天6晚']
const travelBudgetOptions = ['经济', '舒适', '高端']
const travelPrefOptions = ['美食', '人文', '自然', '亲子', '购物', '摄影']
const voices = [
  { label: '男声·沉稳', value: 'FunAudioLLM/CosyVoice2-0.5B:alex' },
  { label: '女声·亲和', value: 'FunAudioLLM/CosyVoice2-0.5B:anna' },
  { label: '男声·活力', value: 'FunAudioLLM/CosyVoice2-0.5B:david' },
  { label: '女声·温柔', value: 'FunAudioLLM/CosyVoice2-0.5B:bella' }
]

const capName = computed(() => CAPABILITIES.find((c) => c.id === capability.value)?.name || '创作')
const fileKind = computed<'image' | 'audio' | 'pdf' | ''>(() => {
  if (['image.img2img', 'image.outpaint', 'image.matte', 'image.skewer', 'video.img2video'].includes(capability.value)) return 'image'
  if (capability.value === 'video.subtitle') return 'audio'
  if (capability.value === 'document.pdf_qa') return 'pdf'
  return ''
})
const needsPrompt = computed(() => !['video.subtitle', 'document.pdf_qa', 'image.skewer'].includes(capability.value))
const promptPlaceholder = computed(() => {
  const map: Record<string, string> = {
    'image.text2img': '描述你想生成的画面，例如：赛博朋克风格的城市夜景，霓虹灯反射在雨后的街道上',
    'image.img2img': '描述希望如何改造这张图，例如：把背景换成海边日落，保持人物不变',
    'image.outpaint': '描述需要扩展出的画面内容，例如：向四周延展为宽阔的雪山全景',
    'image.matte': '可选：描述要保留的主体，例如：保留人物，背景纯白',
    'image.skewer': '可选：补充说明要数什么，例如只数红色手柄的签子',
    'video.text2video': '描述视频画面与动作，例如：一只猫在草地上奔跑，阳光明媚，镜头缓慢推进',
    'video.img2video': '描述画面如何动起来，例如：人物缓缓转头微笑，镜头缓慢推进',
    'audio.tts': '输入要配音的文字，支持长段落',
    'text.prompt': '输入你的想法，例如：一只穿着宇航服的猫站在月球上',
    'text.rewrite': '粘贴需要改写的原文',
    'text.copywriting': '描述文案主题与平台，例如：为一款便携咖啡机写一条小红书种草文案',
    'text.travel': '描述目的地、天数与偏好，例如：帮我规划成都 3 天 2 晚行程，喜欢美食和人文，预算 2000 元',
    'text.summary': '粘贴需要总结的长文',
    'code.helper': '描述你的编码需求，例如：用 Python 实现一个带重试的 HTTP 下载器',
    'code.bugfix': '粘贴报错信息或代码，说明期望行为',
    'code.sql': '用自然语言描述查询需求，例如：统计近 7 天每个渠道的订单数和金额'
  }
  return map[capability.value] || '请输入内容…'
})
const uploadHint = computed(() => {
  if (capability.value === 'image.skewer') return '点击拍照或上传需要计数的物品照片（JPG / PNG）'
  if (fileKind.value === 'image') return '点击上传参考图片（JPG / PNG）'
  if (fileKind.value === 'audio') return '点击上传音频文件（MP3 / WAV / M4A）'
  return '点击上传 PDF 文档'
})
const resultImages = computed(() => (capability.value.startsWith('image.') ? resultFiles.value : []))
const resultVideo = computed(() => (capability.value.startsWith('video.') && capability.value !== 'video.subtitle' ? resultFiles.value[0] || '' : ''))
const resultAudio = computed(() => (capability.value === 'audio.tts' ? resultFiles.value[0] || '' : ''))
const resultHtml = computed(() => renderMarkdown(resultText.value))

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

function toggleTravelPref(pref: string) {
  const index = travelPrefs.value.indexOf(pref)
  if (index >= 0) travelPrefs.value.splice(index, 1)
  else travelPrefs.value.push(pref)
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
  // 防抖：请求未返回前忽略重复点击，避免一次操作创建多个任务、重复扣额度
  if (submitting.value || step.value !== 'submit') return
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
    if (capability.value === 'text.travel') {
      const parts = [`行程天数：${travelDays.value}`, `预算档位：${travelBudget.value}`]
      if (travelPrefs.value.length) parts.push(`偏好：${travelPrefs.value.join('、')}`)
      params.style = parts.join('；')
    }
    if (capability.value === 'image.text2img') params.count = imageCount.value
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
        activeImage.value = 0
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
  activeImage.value = 0
}

function previewSource() {
  if (filePreview.value) uni.previewImage({ urls: [filePreview.value], current: filePreview.value })
}

// 结果页直接拍下一张：选完图立刻自动提交，省去「再次生成 + 开始生成」两次点击
function continueShoot() {
  uni.chooseImage({
    count: 1,
    success: async (res) => {
      step.value = 'submit'
      resultText.value = ''
      resultFiles.value = []
      activeImage.value = 0
      // 先清空上一张，避免新图上传失败时误用旧图的 fileKey
      fileKey.value = ''
      filePreview.value = ''
      await uploadPicked(res.tempFilePaths[0], '')
      if (fileKey.value) submit()
    }
  })
}

function previewAt(index: number) {
  uni.previewImage({ urls: resultImages.value, current: resultImages.value[index] })
}

function onSwipe(e: { detail?: { current?: number } }) {
  activeImage.value = e.detail?.current ?? 0
}

function prevImage() {
  const total = resultImages.value.length
  if (!total) return
  activeImage.value = (activeImage.value - 1 + total) % total
}

function nextImage() {
  const total = resultImages.value.length
  if (!total) return
  activeImage.value = (activeImage.value + 1) % total
}

function fileNameFor(url: string, index: number) {
  const ext = (url.split('?')[0].split('.').pop() || 'png').toLowerCase()
  return `AI作品-${Date.now()}-${index + 1}.${ext}`
}

async function saveImage(url: string, index: number, tip = true) {
  // #ifdef H5
  try {
    const res = await fetch(url)
    if (!res.ok) throw new Error('download failed')
    const blob = await res.blob()
    const objectUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = objectUrl
    a.download = fileNameFor(url, index)
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(objectUrl)
    if (tip) uni.showToast({ icon: 'none', title: '已开始下载' })
  } catch {
    // 兜底：新窗口打开原图，用户可右键保存
    window.open(url, '_blank')
  }
  return
  // #endif
  // #ifndef H5
  uni.downloadFile({
    url,
    success: (res) => {
      if (res.statusCode !== 200) return
      uni.saveFile({
        tempFilePath: res.tempFilePath,
        success: () => { if (tip) uni.showToast({ icon: 'none', title: '已保存到本地' }) }
      })
    }
  })
  // #endif
}

async function downloadImage(index: number) {
  if (downloading.value) return
  const url = resultImages.value[index]
  if (!url) return
  downloading.value = true
  try {
    await saveImage(url, index)
  } finally {
    downloading.value = false
  }
}

async function downloadAllImages() {
  if (downloading.value) return
  downloading.value = true
  try {
    for (let i = 0; i < resultImages.value.length; i += 1) {
      await saveImage(resultImages.value[i], i, false)
      await new Promise((resolve) => setTimeout(resolve, 350))
    }
    uni.showToast({ icon: 'none', title: `已触发 ${resultImages.value.length} 张下载` })
  } finally {
    downloading.value = false
  }
}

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
.opts-row + .opts-label { display: block; margin-top: 14px; }
.primary {
  margin-top: 16px; height: 44px; line-height: 44px; border-radius: 999px;
  background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b; font-weight: 700;
}
.primary.disabled, .primary[disabled] {
  opacity: .55; background: linear-gradient(95deg, #2a8f7a, #2a8f8a); color: rgba(5, 35, 27, .75);
}
.secondary {
  margin-top: 10px; height: 44px; line-height: 44px; border-radius: 999px;
  background: rgba(47, 224, 168, .12); color: #2fe0a8; font-weight: 600;
  border: 1px solid rgba(47, 224, 168, .38);
}
.result-source {
  display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px;
}
.result-source-img {
  width: 100%; height: 150px; border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, .1);
}
.result-source-tag { font-size: 11px; color: #8b97ab; text-align: center; }
.result-btn.disabled { opacity: .5; }
.hint { font-size: 12px; color: #8b97ab; margin-top: 10px; display: block; text-align: center; }
.progress-ring {
  width: 46px; height: 46px; margin: 0 auto 16px; border-radius: 50%;
  border: 3px solid rgba(47, 224, 168, .25); border-top-color: #2fe0a8;
  animation: spin 1s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
.status { font-size: 16px; display: block; }
.result-count { display: block; font-size: 12px; color: #8b97ab; margin-top: 4px; }
.image-carousel { margin-top: 10px; }
.carousel-stage { position: relative; }
.carousel-arrow {
  position: absolute; top: 50%; transform: translateY(-50%);
  width: 32px; height: 32px; border-radius: 50%; z-index: 5;
  display: flex; align-items: center; justify-content: center;
  background: rgba(8, 16, 28, .6); border: 1px solid rgba(255, 255, 255, .16);
}
.carousel-arrow.left { left: 10px; transform: translateY(-50%) rotate(180deg); }
.carousel-arrow.right { right: 10px; }
.image-swiper {
  width: 100%; height: 340px; border-radius: 14px; overflow: hidden;
  background: #0c1524;
}
.carousel-img { width: 100%; height: 100%; display: block; }
.carousel-meta { display: flex; align-items: center; justify-content: space-between; margin-top: 10px; }
.carousel-index {
  padding: 3px 10px; border-radius: 999px; font-size: 11px; color: #dbe5f0;
  background: rgba(255, 255, 255, .08);
}
.carousel-hint { font-size: 11px; color: #7f8ca0; }
.carousel-actions { display: flex; gap: 10px; margin-top: 12px; }
.download-icon { transform: rotate(180deg); }
.result-md { display: block; }
.result-img { width: 100%; border-radius: 10px; margin-top: 10px; }
.result-video { width: 100%; height: 220px; border-radius: 10px; margin-top: 10px; }
.audio-box { margin-top: 12px; padding: 12px; border-radius: 12px; background: rgba(255,255,255,.05); }
.audio-name { font-size: 12px; color: #c6d2e0; margin-left: 8px; }
.audio-player { width: 100%; height: 46px; margin-top: 8px; }
.result-actions { display: flex; gap: 10px; margin-top: 14px; }
.result-btn { display: flex; align-items: center; gap: 6px; padding: 7px 13px; border: 1px solid rgba(255,255,255,.14); border-radius: 999px; font-size: 11.5px; color: #c6d2e0; }
.model-tag { font-size: 12px; color: #8b97ab; margin: 14px 0; display: block; }
</style>
