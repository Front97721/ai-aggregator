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

    <!-- 2. 选择声音 -->
    <view class="card panel">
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

    <!-- 3. 文案 -->
    <view class="card panel">
      <view class="between">
        <text class="panel-title">3. 输入口播文案</text>
        <text class="link" @tap="genScript">{{ writing ? '生成中…' : 'AI 生成文案' }}</text>
      </view>
      <textarea
        v-model="script" class="textarea"
        placeholder="输入数字人要说的内容，例如：大家好，我是小灵，欢迎来到今天的 AI 资讯。"
        placeholder-style="color:#7a8799" :maxlength="2000"
      />
      <button class="primary" :disabled="generating" :loading="generating" @tap="submit">
        {{ generating ? '正在合成视频（配音 + 合成）…' : '生成数字人视频' }}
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
import { ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { ApiError, request } from '../../api/request'
import {
  createDigitalHuman, listDigitalAvatars, listDigitalHumanJobs,
  listDigitalVoices, listPresetVoices
} from '../../api/app'
import type { CreateTaskResult, DigitalAvatar, DigitalHumanJob, DigitalVoice, PresetVoice, TaskView } from '../../api/types'
import { pollTask } from '../../utils/poller'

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

onLoad((options) => {
  if (options?.avatarId) avatarId.value = Number(options.avatarId)
  if (options?.voiceUri) voiceUri.value = decodeURIComponent(options.voiceUri as string)
  if (options?.voiceName) voiceName.value = decodeURIComponent(options.voiceName as string)
})
onShow(load)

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

async function submit() {
  if (!avatarId.value) { uni.showToast({ icon: 'none', title: '请先选择数字形象' }); return }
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
  if (typeof window !== 'undefined') {
    fetch(url).then((r) => r.blob()).then((blob) => {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `digital-human-${Date.now()}.mp4`
      a.click()
      URL.revokeObjectURL(a.href)
      uni.showToast({ icon: 'none', title: '已开始下载' })
    }).catch(() => uni.showToast({ icon: 'none', title: '下载失败' }))
      .finally(() => uni.hideLoading())
    return
  }
  uni.downloadFile({
    url, success: (res) => {
      uni.saveVideoToPhotosAlbum({
        filePath: res.tempFilePath,
        success: () => uni.showToast({ icon: 'none', title: '已保存到相册' }),
        fail: () => uni.showToast({ icon: 'none', title: '保存失败' })
      })
    },
    complete: () => uni.hideLoading()
  })
}
</script>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.panel { padding: 16px; margin-bottom: 12px; background: rgba(20, 27, 42, .78); }
.panel-title { font-size: 14px; font-weight: 600; }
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
