<template>
  <view class="page-shell">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">声音克隆</text>
    </view>

    <view class="card panel">
      <text class="panel-title">上传参考音频</text>
      <text class="panel-desc">建议 5-20 秒清晰人声，并填写音频里实际说的文字，音色相似度会更高。也可以按住下方按钮直接录音。</text>

      <view class="upload" @tap="chooseAudio">
        <template v-if="fileKey">
          <Icon name="mic" :size="26" />
          <text class="upload-name">{{ fileName }}</text>
          <text class="upload-change">重新选择</text>
        </template>
        <template v-else>
          <Icon name="upload" :size="26" />
          <text class="upload-text">上传 MP3 / WAV / M4A 音频</text>
        </template>
      </view>

      <!-- #ifdef H5 -->
      <view class="rec-divider"><text class="rec-divider-text">或长按录音</text></view>
      <view ref="recBtnRef" class="rec-btn" :class="{ active: recording, busy: starting }">
        <Icon name="mic" :size="22" :active="recording" />
        <text class="rec-btn-text">{{ recBtnText }}</text>
      </view>

      <view v-if="recUrl" class="rec-preview">
        <view class="rec-info">
          <text class="rec-name">已录制 {{ recSeconds }} 秒</text>
          <text class="rec-hint">试听确认后可开始克隆，也可以重录</text>
        </view>
        <text class="rec-action" @tap="togglePlay">{{ playing ? '停止' : '试听' }}</text>
        <text class="rec-action redo" @tap="resetRecord">重录</text>
      </view>
      <!-- #endif -->

      <input v-model="name" class="input" placeholder="音色名称，例如：小灵音色" placeholder-style="color:#7a8799" :maxlength="30" />
      <textarea v-model="refText" class="textarea" placeholder="填写参考音频对应的文字内容" placeholder-style="color:#7a8799" :maxlength="500" />
      <button class="primary" :disabled="cloning" :loading="cloning" @tap="submit">
        {{ cloning ? '克隆中…' : '开始克隆音色' }}
      </button>
    </view>

    <view class="section-title">我的克隆音色</view>
    <view v-if="voices.length" class="voice-list">
      <view v-for="v in voices" :key="v.id" class="voice card">
        <view class="voice-icon"><Icon name="mic" :size="20" /></view>
        <view class="voice-info">
          <text class="voice-name">{{ v.name }}</text>
          <text class="voice-meta">{{ v.createdAt ? v.createdAt.replace('T', ' ').slice(0, 16) : '' }}</text>
        </view>
        <text class="voice-use" @tap="useForHuman(v)">用于数字人</text>
        <text class="voice-del" @tap="remove(v)">删除</text>
      </view>
    </view>
    <view v-else class="empty"><Icon name="mic" :size="38" /><text class="muted">还没有克隆音色，上传或录制音频开始克隆</text></view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { ApiError } from '../../api/request'
import { createDigitalVoice, deleteDigitalVoice, listDigitalVoices, uploadAudioFile, uploadFile } from '../../api/app'
import type { DigitalVoice } from '../../api/types'

const MIN_RECORD_SECONDS = 5
const MAX_RECORD_SECONDS = 20
const TARGET_SAMPLE_RATE = 16000

const name = ref('')
const refText = ref('')
const fileKey = ref('')
const fileName = ref('')
const cloning = ref(false)
const voices = ref<DigitalVoice[]>([])

/* ---------- H5 长按录音 ---------- */
const recording = ref(false)
const starting = ref(false)
const liveSeconds = ref(0)
const recSeconds = ref(0)
const recUrl = ref('')
const playing = ref(false)

const recBtnText = computed(() => {
  if (starting.value) return '正在启动麦克风…'
  if (recording.value) return `录音中 ${liveSeconds.value} 秒 · 松手结束`
  return `按住录音（${MIN_RECORD_SECONDS}-${MAX_RECORD_SECONDS} 秒）`
})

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

onShow(load)
onMounted(bindRecButton)
onUnmounted(teardown)

async function load() {
  try { voices.value = await listDigitalVoices() } catch { /* ignore */ }
}
function goBack() { uni.navigateBack() }

function chooseAudio() {
  const choose = (uni as any).chooseFile
  if (typeof choose !== 'function') { uni.showToast({ icon: 'none', title: '请使用 H5 端上传音频' }); return }
  choose.call(uni, {
    count: 1,
    extension: ['.mp3', '.wav', '.m4a'],
    success: async (res: { tempFilePaths: string[] }) => {
      const path = res.tempFilePaths[0]
      uni.showLoading({ title: '上传中…' })
      try {
        const up = await uploadFile(path)
        resetRecord()
        fileKey.value = up.fileKey
        fileName.value = path.split('/').pop() || '参考音频'
      } catch {
        uni.showToast({ icon: 'none', title: '上传失败' })
      } finally { uni.hideLoading() }
    }
  })
}

/* ---------- 录音：按住开始、松手结束 ---------- */
// uni-app 的 view 对 mousedown 等原生事件透传不稳定，H5 下直接绑定 DOM 监听
function bindRecButton() {
  if (typeof window === 'undefined') return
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
  if (cloning.value || starting.value || recording.value) return
  if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    uni.showToast({ icon: 'none', title: '当前浏览器不支持录音，请上传音频文件' })
    return
  }
  if (playing.value) stopPlay()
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
    clearPreview()
    recFile = file
    recUrl.value = URL.createObjectURL(file)
    recSeconds.value = Math.min(MAX_RECORD_SECONDS, Math.max(1, Math.round(elapsedAtStop)))
    fileKey.value = ''
    fileName.value = ''
  } catch {
    uni.showToast({ icon: 'none', title: '录音处理失败，请重新录制' })
  }
}

function togglePlay() {
  if (!recUrl.value) return
  if (playing.value) { stopPlay(); return }
  stopPlay()
  audioEl = new Audio(recUrl.value)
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

function clearPreview() {
  if (recUrl.value) URL.revokeObjectURL(recUrl.value)
  recUrl.value = ''
  recFile = null
  recSeconds.value = 0
}

function resetRecord() {
  stopPlay()
  clearPreview()
}

function teardown() {
  disposed = true
  resetRecord()
  unbindRecButton()
  held = false
  recording.value = false
  if (tickTimer !== null) { clearInterval(tickTimer); tickTimer = null }
  if (stopTimer !== null) { clearTimeout(stopTimer); stopTimer = null }
  if (recorder && recorder.state !== 'inactive') recorder.stop()
  releaseMic()
}

/** MediaRecorder 产出 webm/mp4，解码后统一转成 16k 单声道 WAV，兼容音色克隆接口。 */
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
    return new File([wav], `voice-ref-${Date.now()}.wav`, { type: 'audio/wav' })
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

/* ---------- 克隆 ---------- */
async function submit() {
  if (!fileKey.value && !recFile) { uni.showToast({ icon: 'none', title: '请先上传或录制参考音频' }); return }
  if (!name.value.trim()) { uni.showToast({ icon: 'none', title: '请输入音色名称' }); return }
  if (!refText.value.trim()) { uni.showToast({ icon: 'none', title: '请填写参考音频文字' }); return }
  cloning.value = true
  try {
    if (!fileKey.value && recFile) {
      const up = await uploadAudioFile(recFile)
      fileKey.value = up.fileKey
      fileName.value = '录制的参考音频'
    }
    await createDigitalVoice(name.value.trim(), fileKey.value, refText.value.trim())
    uni.showToast({ icon: 'none', title: '音色克隆成功' })
    fileKey.value = ''
    fileName.value = ''
    name.value = ''
    refText.value = ''
    resetRecord()
    await load()
  } catch (e) {
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '克隆失败' })
  } finally { cloning.value = false }
}

function useForHuman(v: DigitalVoice) {
  uni.navigateTo({
    url: `/pages/digital/human?voiceUri=${encodeURIComponent(v.voiceUri)}&voiceName=${encodeURIComponent(v.name)}`
  })
}

function remove(v: DigitalVoice) {
  uni.showModal({
    title: '删除音色', content: '删除后不可恢复，确定删除？', confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      try { await deleteDigitalVoice(v.id); await load() } catch { uni.showToast({ icon: 'none', title: '删除失败' }) }
    }
  })
}
</script>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.panel { padding: 16px; background: rgba(20, 27, 42, .78); }
.panel-title { font-size: 14px; font-weight: 600; display: block; }
.panel-desc { font-size: 11px; color: #8b97ab; display: block; margin: 8px 0 12px; line-height: 1.6; }
.upload {
  height: 120px; border-radius: 14px; border: 1px dashed rgba(120,170,210,.45);
  background: rgba(47,224,168,.04); display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 7px;
}
.upload-text { font-size: 12px; color: #8b97ab; }
.upload-name { font-size: 12px; color: #dbe5f0; }
.upload-change { font-size: 11px; color: #2fe0a8; }
.rec-divider { display: flex; align-items: center; gap: 10px; margin: 14px 0 10px; }
.rec-divider::before, .rec-divider::after { content: ''; flex: 1; height: 1px; background: rgba(255,255,255,.08); }
.rec-divider-text { font-size: 11px; color: #5f6d80; }
.rec-btn {
  height: 44px; border-radius: 999px; border: 1px solid rgba(47,224,168,.4);
  background: rgba(47,224,168,.08); display: flex; align-items: center; justify-content: center; gap: 8px;
  user-select: none; -webkit-user-select: none; -webkit-touch-callout: none;
}
.rec-btn.active { background: rgba(255,107,107,.16); border-color: rgba(255,107,107,.55); }
.rec-btn.busy { opacity: .7; }
.rec-btn-text { font-size: 12px; color: #2fe0a8; }
.rec-btn.active .rec-btn-text { color: #ff9d9d; }
.rec-preview {
  margin-top: 10px; padding: 10px 12px; border-radius: 12px;
  background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.08);
  display: flex; align-items: center; gap: 12px;
}
.rec-info { flex: 1; display: flex; flex-direction: column; gap: 3px; }
.rec-name { font-size: 12px; color: #dbe5f0; }
.rec-hint { font-size: 10px; color: #8b97ab; }
.rec-action { font-size: 11px; color: #2fe0a8; padding: 5px 10px; border-radius: 999px; background: rgba(47,224,168,.12); }
.rec-action.redo { color: #ffb08a; background: rgba(255,138,138,.12); }
.input { height: 42px; margin-top: 12px; padding: 0 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.textarea { width: 100%; min-height: 80px; margin-top: 10px; padding: 10px 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.primary { margin-top: 14px; height: 44px; line-height: 44px; border-radius: 999px; background: linear-gradient(95deg,#36e6b0,#2ecbc0); color: #05231b; font-weight: 700; font-size: 14px; }
.primary[disabled] { opacity: .6; }
.voice { display: flex; align-items: center; gap: 10px; padding: 12px; margin-bottom: 10px; background: rgba(20, 27, 42, .78); }
.voice-icon { width: 38px; height: 38px; border-radius: 50%; background: rgba(139,108,255,.2); display: flex; align-items: center; justify-content: center; }
.voice-info { flex: 1; display: flex; flex-direction: column; gap: 4px; }
.voice-name { font-size: 13px; color: #eef3f8; }
.voice-meta { font-size: 10px; color: #8b97ab; }
.voice-use { font-size: 11px; color: #2fe0a8; padding: 5px 9px; border-radius: 999px; background: rgba(47,224,168,.12); }
.voice-del { font-size: 11px; color: #ff8a8a; }
.empty { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 50px 0; }
</style>
