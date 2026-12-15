<template>
  <view class="page-shell">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">生成数字人</text>
    </view>

    <!-- 1. 选择形象 -->
    <view class="card panel">
      <view class="between">
        <text class="panel-title">1. 选择数字形象</text>
        <text class="link" @tap="goAvatar">去克隆形象 ›</text>
      </view>
      <scroll-view v-if="avatars.length" scroll-x class="avatar-scroll">
        <view
          v-for="a in avatars" :key="a.id"
          class="avatar-chip" :class="{ active: avatarId === a.id }"
          @tap="avatarId = a.id"
        >
          <image :src="a.imageUrl" class="avatar-thumb" mode="aspectFill" />
          <text class="avatar-name">{{ a.name }}</text>
        </view>
      </scroll-view>
      <view v-else class="empty-inline" @tap="goAvatar">
        <Icon name="user" :size="22" /><text class="muted">还没有形象，点击去克隆</text>
      </view>
    </view>

    <!-- 2. 选择声音（文本驱动时使用） -->
    <view v-if="mode === 'text'" class="card panel">
      <view class="between">
        <text class="panel-title">2. 选择声音</text>
        <text class="link" @tap="goVoice">去克隆音色 ›</text>
      </view>
      <text v-if="voices.length" class="sub-label">我的克隆音色</text>
      <view v-if="voices.length" class="chips">
        <text
          v-for="v in voices" :key="v.id"
          class="chip" :class="{ active: voiceUri === v.voiceUri }"
          @tap="pickVoice(v.voiceUri, v.name)"
        >{{ v.name }}</text>
      </view>
      <text class="sub-label">内置音色</text>
      <view class="chips">
        <text
          v-for="p in presets" :key="p.uri"
          class="chip" :class="{ active: voiceUri === p.uri }"
          @tap="pickVoice(p.uri, p.name)"
        >{{ p.name }}</text>
      </view>
    </view>
    <view v-else class="card panel">
      <text class="panel-title">2. 声音来自你的录音</text>
      <text class="panel-desc">语音驱动会复刻录音里的音色，不需要再选声音。</text>
    </view>

    <!-- 3. 口播内容：文本驱动 / 语音驱动 -->
    <view class="card panel">
      <view class="between">
        <text class="panel-title">3. {{ mode === 'text' ? '输入口播文案' : '录制口播语音' }}</text>
        <text v-if="mode === 'text'" class="link" @tap="genScript">{{ writing ? '生成中…' : 'AI 生成文案' }}</text>
      </view>

      <view class="drive-tabs">
        <text
          class="drive-tab" :class="{ active: mode === 'text' }"
          @tap="switchMode('text')"
        >文本驱动</text>
        <text
          class="drive-tab" :class="{ active: mode === 'audio' }"
          @tap="switchMode('audio')"
        >语音驱动</text>
      </view>

      <template v-if="mode === 'text'">
        <textarea
          v-model="script" class="textarea"
          placeholder="输入数字人要说的内容，例如：大家好，我是小灵，欢迎来到今天的 AI 资讯。"
          placeholder-style="color:#7a8799" :maxlength="2000"
        />
      </template>

      <template v-else>
        <text class="audio-tip">长按下方按钮开始录制，说完松手</text>
        <view class="rec-stage">
          <view class="rec-wave" :class="{ on: recording }">
            <text v-for="i in 12" :key="i" class="wave-bar" :style="{ animationDelay: (i * 70) + 'ms' }" />
          </view>
          <view ref="recBtnRef" class="rec-circle" :class="{ active: recording, busy: starting }">
            <Icon name="mic" :size="30" :active="recording" />
          </view>
        </view>
        <text class="rec-tip">{{ recBtnText }}</text>
        <view class="audio-divider"><text class="audio-divider-text">或者</text></view>
        <text class="audio-upload" @tap="chooseAudio">选择音频上传</text>

        <view v-if="audioSource" class="audio-preview">
          <view class="audio-info">
            <text class="audio-name">{{ audioSource }}</text>
            <text class="audio-hint">确认后点击下方生成，会按这段音频驱动口播</text>
          </view>
          <text class="audio-action" @tap="togglePlay">{{ playing ? '停止' : '试听' }}</text>
          <text class="audio-action redo" @tap="resetAudio">重选</text>
        </view>
      </template>

      <button class="primary" :disabled="generating" :loading="generating" @tap="submit">
        {{ generating ? (mode === 'text' ? '正在合成视频（配音 + 合成）…' : '正在识别并合成视频…') : '生成数字人视频' }}
      </button>
    </view>

    <!-- 结果 -->
    <view v-if="latest" class="card result">
      <text class="result-title">数字人视频已生成</text>
      <video :src="latest.videoUrl" class="result-video" controls />
      <text class="result-script">{{ latest.script }}</text>
      <view class="result-actions">
        <view class="btn-ghost result-btn" @tap="download(latest.videoUrl)">下载视频</view>
        <view class="btn-primary result-btn" @tap="goAssets">在素材中查看</view>
      </view>
    </view>

    <view class="section-title">最近数字人视频</view>
    <view v-if="jobs.length" class="jobs">
      <view v-for="j in jobs" :key="j.id" class="job card" @tap="playJob(j)">
        <image v-if="j.avatarUrl" :src="j.avatarUrl" class="job-thumb" mode="aspectFill" />
        <view class="job-info">
          <text class="job-script">{{ j.script }}</text>
          <text class="job-meta">{{ j.voiceName }} · {{ j.createdAt ? j.createdAt.replace('T', ' ').slice(0, 16) : '' }}</text>
        </view>
        <Icon name="videoplay" :size="20" />
      </view>
    </view>
    <view v-else class="empty"><Icon name="videoplay" :size="38" /><text class="muted">还没有数字人视频</text></view>
  </view>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { ApiError, request } from '../../api/request'
import {
  createDigitalHuman, createDigitalHumanByVoice, listDigitalAvatars, listDigitalHumanJobs,
  listDigitalVoices, listPresetVoices, uploadAudioFile, uploadFile
} from '../../api/app'
import type { CreateTaskResult, DigitalAvatar, DigitalHumanJob, DigitalVoice, PresetVoice, TaskView } from '../../api/types'
import { pollTask } from '../../utils/poller'

const MIN_RECORD_SECONDS = 3
const MAX_RECORD_SECONDS = 60
const TARGET_SAMPLE_RATE = 16000

type DriveMode = 'text' | 'audio'

const avatars = ref<DigitalAvatar[]>([])
const voices = ref<DigitalVoice[]>([])
const presets = ref<PresetVoice[]>([])
const jobs = ref<DigitalHumanJob[]>([])
const avatarId = ref<number | null>(null)
const voiceUri = ref('')
const voiceName = ref('')
const script = ref('')
const generating = ref(false)
const writing = ref(false)
const latest = ref<DigitalHumanJob | null>(null)

/* ---------- 文本驱动 / 语音驱动 ---------- */
const mode = ref<DriveMode>('text')
const audioFileKey = ref('')
const audioName = ref('')
const audioUrl = ref('')
const recording = ref(false)
const starting = ref(false)
const liveSeconds = ref(0)
const playing = ref(false)

let recFile: File | null = null
let recorder: MediaRecorder | null = null
let micStream: MediaStream | null = null
let chunks: BlobPart[] = []
let startedAt = 0
let held = false
let autoStopped = false
let elapsedAtStop = 0
let lastTouchAt = 0
let tickTimer: number | null = null
let stopTimer: number | null = null
let audioEl: HTMLAudioElement | null = null
let recBtnEl: HTMLElement | null = null
let disposed = false

const recBtnRef = ref<any>(null)

const recBtnText = computed(() => {
  if (starting.value) return '正在启动麦克风…'
  if (recording.value) return `录音中 ${liveSeconds.value} 秒 · 松手结束`
  return `长按录音（${MIN_RECORD_SECONDS}-${MAX_RECORD_SECONDS} 秒）`
})

const audioSource = computed(() => {
  if (!audioUrl.value) return ''
  if (audioName.value) return audioName.value
  return `已录制 ${elapsedAtStop ? Math.max(1, Math.round(elapsedAtStop)) : liveSeconds.value} 秒`
})

onLoad((options) => {
  if (options?.avatarId) avatarId.value = Number(options.avatarId)
  if (options?.voiceUri) voiceUri.value = decodeURIComponent(options.voiceUri as string)
  if (options?.voiceName) voiceName.value = decodeURIComponent(options.voiceName as string)
})
onShow(load)
onMounted(bindRecButton)
onUnmounted(teardown)


async function load() {
  try {
    avatars.value = await listDigitalAvatars()
    if (!avatarId.value && avatars.value.length) avatarId.value = avatars.value[0].id
  } catch { /* ignore */ }
  try { voices.value = await listDigitalVoices() } catch { /* ignore */ }
  try { presets.value = await listPresetVoices() } catch { /* ignore */ }
  if (!voiceUri.value) {
    if (voices.value.length) pickVoice(voices.value[0].voiceUri, voices.value[0].name)
    else if (presets.value.length) pickVoice(presets.value[0].uri, presets.value[0].name)
  }
  try { jobs.value = await listDigitalHumanJobs(1, 10) } catch { /* ignore */ }
}

function goBack() { uni.navigateBack() }
function goAvatar() { uni.navigateTo({ url: '/pages/digital/avatar' }) }
function goVoice() { uni.navigateTo({ url: '/pages/digital/voice' }) }
function goAssets() { uni.redirectTo({ url: '/pages/assets/assets' }) }
function pickVoice(uri: string, name: string) { voiceUri.value = uri; voiceName.value = name }

function switchMode(next: DriveMode) {
  if (mode.value === next) return
  stopPlay()
  if (recording.value) stopRecord()
  unbindRecButton()
  mode.value = next
  // 录音按钮只在语音驱动下渲染，切换后重新绑定长按事件
  if (next === 'audio') nextTick(bindRecButton)
}

/* ---------- 选择音频上传（H5） ---------- */
function chooseAudio() {
  const choose = (uni as any).chooseFile
  if (typeof choose !== 'function') { uni.showToast({ icon: 'none', title: '请使用 H5 端上传音频' }); return }
  choose.call(uni, {
    count: 1,
    extension: ['.mp3', '.wav', '.m4a', '.aac'],
    success: async (res: { tempFilePaths: string[]; tempFiles?: Array<{ name?: string }> }) => {
      const path = res.tempFilePaths[0]
      const picked = res.tempFiles && res.tempFiles[0] ? res.tempFiles[0].name || '' : ''
      uni.showLoading({ title: '上传中…' })
      try {
        const up = await uploadFile(path)
        resetAudio()
        audioFileKey.value = up.fileKey
        audioName.value = picked || '已选音频'
        audioUrl.value = path
      } catch {
        uni.showToast({ icon: 'none', title: '上传失败' })
      } finally { uni.hideLoading() }
    }
  })
}

/* ---------- 长按录音：按住开始、松手结束 ---------- */
// uni-app 的 view 对 mousedown 等原生事件透传不稳定，H5 下直接绑定 DOM 监听
function bindRecButton() {
  if (typeof window === 'undefined' || recBtnEl) return
  const host = recBtnRef.value
  recBtnEl = (host && host.$el instanceof HTMLElement ? host.$el : host) as HTMLElement | null
  if (!recBtnEl || typeof recBtnEl.addEventListener !== 'function') return
  recBtnEl.addEventListener('touchstart', onTouchStart, { passive: false })
  recBtnEl.addEventListener('touchend', onTouchEnd)
  recBtnEl.addEventListener('touchcancel', onTouchEnd)
  recBtnEl.addEventListener('mousedown', onMouseDown)
  window.addEventListener('mouseup', onMouseUp)
  window.addEventListener('mouseleave', onMouseUp)
}

function onTouchStart(e: TouchEvent) {
  e.preventDefault()
  lastTouchAt = Date.now()
  pressStart()
}
function onTouchEnd(e: TouchEvent) {
  e.preventDefault()
  lastTouchAt = Date.now()
  pressEnd()
}
// 触摸设备在 touchend 后可能补发 mousedown/mouseup，短时间内的鼠标事件直接忽略
function onMouseDown(e: MouseEvent) {
  if (Date.now() - lastTouchAt < 800) return
  e.preventDefault()
  pressStart()
}
function onMouseUp() {
  if (Date.now() - lastTouchAt < 800) return
  pressEnd()
}

function unbindRecButton() {
  if (recBtnEl) {
    recBtnEl.removeEventListener('touchstart', onTouchStart)
    recBtnEl.removeEventListener('touchend', onTouchEnd)
    recBtnEl.removeEventListener('touchcancel', onTouchEnd)
    recBtnEl.removeEventListener('mousedown', onMouseDown)
    recBtnEl = null
  }
  if (typeof window !== 'undefined') {
    window.removeEventListener('mouseup', onMouseUp)
    window.removeEventListener('mouseleave', onMouseUp)
  }
}

async function pressStart() {
  if (generating.value || starting.value || recording.value) return
  if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    uni.showToast({ icon: 'none', title: '当前浏览器不支持录音，请选择音频上传' })
    return
  }
  stopPlay()
  held = true
  starting.value = true
  autoStopped = false
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true }
    })
    if (!held) {
      stream.getTracks().forEach((t) => t.stop())
      starting.value = false
      return
    }
    micStream = stream
    chunks = []
    recorder = new MediaRecorder(stream)
    recorder.ondataavailable = (ev: BlobEvent) => { if (ev.data && ev.data.size) chunks.push(ev.data) }
    recorder.onstop = () => { void finishRecord() }
    recorder.start()
    startedAt = Date.now()
    liveSeconds.value = 0
    recording.value = true
    starting.value = false
    tickTimer = window.setInterval(() => {
      liveSeconds.value = Math.min(MAX_RECORD_SECONDS, Math.floor((Date.now() - startedAt) / 1000))
    }, 200)
    stopTimer = window.setTimeout(() => {
      if (!recording.value) return
      autoStopped = true
      uni.showToast({ icon: 'none', title: `已到 ${MAX_RECORD_SECONDS} 秒上限，自动结束` })
      stopRecord()
    }, MAX_RECORD_SECONDS * 1000)
  } catch {
    held = false
    starting.value = false
    recording.value = false
    releaseMic()
    uni.showToast({ icon: 'none', title: '无法使用麦克风，请检查浏览器权限' })
  }
}

function pressEnd() {
  held = false
  if (starting.value) return
  if (recording.value) stopRecord()
}

function stopRecord() {
  if (tickTimer !== null) { clearInterval(tickTimer); tickTimer = null }
  if (stopTimer !== null) { clearTimeout(stopTimer); stopTimer = null }
  elapsedAtStop = startedAt ? (Date.now() - startedAt) / 1000 : 0
  recording.value = false
  if (recorder && recorder.state !== 'inactive') recorder.stop()
  releaseMic()
}

function releaseMic() {
  if (micStream) {
    micStream.getTracks().forEach((t) => t.stop())
    micStream = null
  }
}

async function finishRecord() {
  const blob = new Blob(chunks, { type: recorder?.mimeType || 'audio/webm' })
  chunks = []
  recorder = null
  if (disposed) return
  if (autoStopped) {
    autoStopped = false
  } else if (elapsedAtStop < MIN_RECORD_SECONDS) {
    uni.showToast({ icon: 'none', title: `录音需至少 ${MIN_RECORD_SECONDS} 秒，请按住重录` })
    return
  }
  if (!blob.size) {
    uni.showToast({ icon: 'none', title: '没有录到声音，请重试' })
    return
  }
  try {
    const file = await blobToWavFile(blob)
    const seconds = Math.min(MAX_RECORD_SECONDS, Math.max(1, Math.round(elapsedAtStop)))
    resetAudio()
    recFile = file
    elapsedAtStop = seconds
    audioUrl.value = URL.createObjectURL(file)
  } catch {
    uni.showToast({ icon: 'none', title: '录音处理失败，请重新录制' })
  }
}

function togglePlay() {
  if (!audioUrl.value) return
  if (playing.value) { stopPlay(); return }
  stopPlay()
  audioEl = new Audio(audioUrl.value)
  audioEl.onended = () => { playing.value = false }
  audioEl.play().then(() => { playing.value = true }).catch(() => {
    playing.value = false
    uni.showToast({ icon: 'none', title: '试听失败，请重录' })
  })
}

function stopPlay() {
  if (audioEl) {
    audioEl.pause()
    audioEl.onended = null
    audioEl = null
  }
  playing.value = false
}

function resetAudio() {
  stopPlay()
  if (audioUrl.value && audioUrl.value.startsWith('blob:')) URL.revokeObjectURL(audioUrl.value)
  audioUrl.value = ''
  audioName.value = ''
  audioFileKey.value = ''
  recFile = null
  elapsedAtStop = 0
}

function teardown() {
  disposed = true
  resetAudio()
  unbindRecButton()
  held = false
  recording.value = false
  if (tickTimer !== null) { clearInterval(tickTimer); tickTimer = null }
  if (stopTimer !== null) { clearTimeout(stopTimer); stopTimer = null }
  if (recorder && recorder.state !== 'inactive') recorder.stop()
  releaseMic()
}

/** MediaRecorder 产出 webm/mp4，解码后统一转成 16k 单声道 WAV，兼容识别与音色复刻接口。 */
async function blobToWavFile(blob: Blob): Promise<File> {
  const ctx = new AudioContext()
  try {
    const decoded = await ctx.decodeAudioData(await blob.arrayBuffer())
    const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * TARGET_SAMPLE_RATE)), TARGET_SAMPLE_RATE)
    const source = offline.createBufferSource()
    source.buffer = decoded
    source.connect(offline.destination)
    source.start()
    const rendered = await offline.startRendering()
    const wav = encodeWav(rendered.getChannelData(0), TARGET_SAMPLE_RATE)
    return new File([wav], `drive-audio-${Date.now()}.wav`, { type: 'audio/wav' })
  } finally {
    void ctx.close()
  }
}

function encodeWav(samples: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2)
  const view = new DataView(buffer)
  const writeString = (offset: number, text: string) => {
    for (let i = 0; i < text.length; i += 1) view.setUint8(offset + i, text.charCodeAt(i))
  }
  writeString(0, 'RIFF')
  view.setUint32(4, 36 + samples.length * 2, true)
  writeString(8, 'WAVE')
  writeString(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  writeString(36, 'data')
  view.setUint32(40, samples.length * 2, true)
  let offset = 44
  for (let i = 0; i < samples.length; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    offset += 2
  }
  return new Blob([view], { type: 'audio/wav' })
}

async function submit() {
  if (!avatarId.value) { uni.showToast({ icon: 'none', title: '请先选择数字形象' }); return }
  if (mode.value === 'audio') { await submitByVoice(); return }
  if (!voiceUri.value) { uni.showToast({ icon: 'none', title: '请选择声音' }); return }
  if (!script.value.trim()) { uni.showToast({ icon: 'none', title: '请输入口播文案' }); return }
  generating.value = true
  try {
    const job = await createDigitalHuman({
      avatarId: avatarId.value, voiceUri: voiceUri.value,
      voiceName: voiceName.value, script: script.value.trim()
    })
    latest.value = job
    uni.showToast({ icon: 'none', title: '数字人视频已生成' })
    await load()
  } catch (e) {
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '生成失败' })
  } finally { generating.value = false }
}

/** 语音驱动：录音 / 上传音频 → 识别文案 + 复刻音色 → 驱动形象出片。 */
async function submitByVoice() {
  if (!audioFileKey.value && !recFile) {
    uni.showToast({ icon: 'none', title: '请先录制或上传音频' })
    return
  }
  generating.value = true
  try {
    if (!audioFileKey.value && recFile) {
      const up = await uploadAudioFile(recFile)
      audioFileKey.value = up.fileKey
    }
    const job = await createDigitalHumanByVoice({
      avatarId: avatarId.value!, audioFileKey: audioFileKey.value
    })
    latest.value = job
    script.value = job.script
    uni.showToast({ icon: 'none', title: '数字人视频已生成' })
    resetAudio()
    await load()
  } catch (e) {
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '生成失败' })
  } finally { generating.value = false }
}

async function genScript() {
  if (writing.value) return
  const avatar = avatars.value.find((a) => a.id === avatarId.value)
  writing.value = true
  try {
    const result = await request<CreateTaskResult>({
      url: '/tasks', method: 'POST',
      data: {
        capability: 'text.copywriting',
        input: {
          prompt: `为数字人“${avatar?.name || '主播'}”写一段 60 字以内的自我介绍短视频口播文案，口语化、有亲和力`
        },
        async: true
      }
    })
    pollTask(result.taskId, (task: TaskView) => {
      if (task.status === 'succeeded' && task.output?.text) {
        script.value = task.output.text
        writing.value = false
        uni.showToast({ icon: 'none', title: '文案已生成' })
      } else if (task.status === 'failed' || task.status === 'rejected') {
        writing.value = false
        uni.showToast({ icon: 'none', title: task.errorCode || '生成失败' })
      }
    }, (task) => ['succeeded', 'failed', 'rejected'].includes(task.status))
  } catch (e) {
    writing.value = false
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '生成失败' })
  }
}

function playJob(j: DigitalHumanJob) {
  if (typeof (uni as any).previewMedia === 'function') {
    (uni as any).previewMedia({ sources: [{ url: j.videoUrl, type: 'video' }] })
    return
  }
  uni.showToast({ icon: 'none', title: '请长按下载或到素材中查看' })
}

function download(url: string) {
  uni.showLoading({ title: '下载中…' })
  // #ifdef H5
  fetch(url).then((r) => r.blob()).then((blob) => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `digital-human-${Date.now()}.mp4`
    a.click()
    URL.revokeObjectURL(a.href)
    uni.showToast({ icon: 'none', title: '已开始下载' })
  }).catch(() => uni.showToast({ icon: 'none', title: '下载失败' }))
    .finally(() => uni.hideLoading())
  // #endif
  // #ifndef H5
  uni.downloadFile({
    url,
    success: (res) => {
      uni.saveVideoToPhotosAlbum({
        filePath: res.tempFilePath,
        success: () => uni.showToast({ icon: 'none', title: '已保存到相册' }),
        fail: () => uni.showToast({ icon: 'none', title: '保存失败' })
      })
    },
    fail: () => uni.showToast({ icon: 'none', title: '下载失败' }),
    complete: () => uni.hideLoading()
  })
  // #endif
}
</script>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.panel { padding: 16px; margin-bottom: 12px; background: rgba(20, 27, 42, .78); }
.panel-title { font-size: 14px; font-weight: 600; }
.panel-desc { display: block; font-size: 11px; color: #8b97ab; margin-top: 8px; line-height: 1.6; }
.drive-tabs { display: flex; align-items: center; gap: 26px; margin: 14px 0 4px; }
.drive-tab { position: relative; font-size: 13px; color: #8b97ab; padding-bottom: 7px; }
.drive-tab.active { color: #62a3ff; font-weight: 600; }
.drive-tab.active::after {
  content: ''; position: absolute; left: 50%; bottom: 0; transform: translateX(-50%);
  width: 22px; height: 2px; border-radius: 2px; background: #62a3ff;
}
.audio-tip { display: block; text-align: center; font-size: 11px; color: #8b97ab; margin-top: 10px; }
.rec-stage { position: relative; height: 150px; display: flex; align-items: center; justify-content: center; margin-top: 6px; }
.rec-wave {
  position: absolute; left: 0; right: 0; top: 50%; transform: translateY(-50%);
  display: flex; align-items: center; justify-content: center; gap: 6px; opacity: .35;
}
.wave-bar {
  width: 2px; height: 14px; border-radius: 2px;
  background: linear-gradient(180deg, rgba(98,163,255,.9), rgba(47,224,168,.9));
}
.rec-wave.on { opacity: .95; }
.rec-wave.on .wave-bar { animation: wavePulse .9s ease-in-out infinite; }
@keyframes wavePulse { 0%, 100% { height: 10px; } 50% { height: 44px; } }
.rec-circle {
  position: relative; z-index: 1; width: 92px; height: 92px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  background: radial-gradient(circle at 50% 45%, rgba(47,224,168,.28), rgba(98,163,255,.22));
  border: 1px solid rgba(98,163,255,.45);
  box-shadow: 0 0 0 10px rgba(98,163,255,.06), inset 0 0 24px rgba(47,224,168,.18);
  user-select: none; -webkit-user-select: none; -webkit-touch-callout: none;
}
.rec-circle.active {
  border-color: rgba(255,107,107,.75);
  background: radial-gradient(circle at 50% 45%, rgba(255,107,107,.4), rgba(255,170,90,.28));
  box-shadow: 0 0 0 12px rgba(255,107,107,.12), inset 0 0 24px rgba(255,107,107,.3);
  animation: recBreath 1.2s ease-in-out infinite;
}
@keyframes recBreath { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.05); } }
.rec-circle.busy { opacity: .7; }
.rec-tip { display: block; text-align: center; font-size: 11.5px; color: #2fe0a8; margin-top: 6px; }
.audio-divider { display: flex; align-items: center; gap: 10px; margin: 14px 0 10px; }
.audio-divider::before, .audio-divider::after { content: ''; flex: 1; height: 1px; background: rgba(255,255,255,.08); }
.audio-divider-text { font-size: 11px; color: #5f6d80; }
.audio-upload { display: block; text-align: center; font-size: 12.5px; color: #62a3ff; padding: 4px 0 2px; }
.audio-preview {
  margin-top: 12px; padding: 10px 12px; border-radius: 12px;
  background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.08);
  display: flex; align-items: center; gap: 12px;
}
.audio-info { flex: 1; display: flex; flex-direction: column; gap: 3px; }
.audio-name { font-size: 12px; color: #dbe5f0; }
.audio-hint { font-size: 10px; color: #8b97ab; }
.audio-action { font-size: 11px; color: #2fe0a8; padding: 5px 10px; border-radius: 999px; background: rgba(47,224,168,.12); }
.audio-action.redo { color: #ffb08a; background: rgba(255,138,138,.12); }
.link { font-size: 11.5px; color: #2fe0a8; }
.avatar-scroll { white-space: nowrap; margin-top: 12px; }
.avatar-chip { display: inline-flex; flex-direction: column; align-items: center; gap: 6px; margin-right: 12px; padding: 6px; border-radius: 12px; border: 1px solid transparent; }
.avatar-chip.active { border-color: #2fe0a8; background: rgba(47,224,168,.1); }
.avatar-thumb { width: 78px; height: 96px; border-radius: 10px; }
.avatar-name { font-size: 10.5px; color: #c6d2e0; max-width: 80px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.empty-inline { display: flex; align-items: center; gap: 10px; padding: 22px 0 6px; }
.sub-label { display: block; font-size: 11px; color: #8b97ab; margin: 12px 0 8px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { padding: 7px 13px; border-radius: 999px; font-size: 11.5px; color: #c6d2e0; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); }
.chip.active { color: #05231b; background: linear-gradient(95deg,#36e6b0,#2ecbc0); border-color: transparent; font-weight: 700; }
.textarea { width: 100%; min-height: 110px; margin-top: 12px; padding: 10px 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.primary { margin-top: 14px; height: 44px; line-height: 44px; border-radius: 999px; background: linear-gradient(95deg,#36e6b0,#2ecbc0); color: #05231b; font-weight: 700; font-size: 14px; }
.primary[disabled] { opacity: .6; }
.result { padding: 16px; margin-bottom: 6px; background: rgba(20, 27, 42, .78); }
.result-title { font-size: 14px; font-weight: 600; display: block; margin-bottom: 10px; }
.result-video { width: 100%; height: 220px; border-radius: 12px; background: #000; }
.result-script { display: block; font-size: 11.5px; color: #9aa7ba; line-height: 1.6; margin-top: 10px; }
.result-actions { display: flex; gap: 10px; margin-top: 12px; }
.result-btn { flex: 1; height: 40px; line-height: 40px; text-align: center; border-radius: 999px; font-size: 12.5px; }
.job { display: flex; align-items: center; gap: 10px; padding: 10px; margin-bottom: 10px; background: rgba(20, 27, 42, .78); }
.job-thumb { width: 52px; height: 64px; border-radius: 8px; flex-shrink: 0; }
.job-info { flex: 1; display: flex; flex-direction: column; gap: 5px; }
.job-script { font-size: 12px; color: #dbe5f0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.job-meta { font-size: 10px; color: #8b97ab; }
.empty { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 50px 0; }
</style>
