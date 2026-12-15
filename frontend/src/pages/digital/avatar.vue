<template>
  <view class="page-shell">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">形象克隆</text>
    </view>

    <view class="card panel">
      <text class="panel-title">上传一段正面视频</text>
      <text class="panel-desc">真实模型会保留五官特征，从视频中还原人物形象，生成可用于数字人视频的专业形象照。</text>

      <view class="upload" @tap="onUploadTap">
        <video v-if="preview" :src="preview" class="upload-video" object-fit="contain" />
        <template v-else>
          <Icon name="upload" :size="28" />
          <text class="upload-text">点击上传人物视频</text>
          <text class="upload-hint">MP4 / MOV · 30 秒至 6 分钟 · 不超过 300M</text>
        </template>
      </view>

      <view v-if="preview" class="upload-meta">
        <text class="meta-text">{{ fileMeta }}</text>
        <text class="meta-change" @tap="openGuide">重新选择</text>
      </view>
      <view class="guide-link" @tap="openGuide">查看视频拍摄要求 ›</view>

      <input v-model="name" class="input" placeholder="形象名称，例如：主播小灵" placeholder-style="color:#7a8799" :maxlength="30" />
      <button class="primary" :disabled="cloning" :loading="cloning" @tap="submit">
        {{ cloning ? '克隆中，约需 30 秒…' : '开始克隆形象' }}
      </button>
    </view>

    <view v-if="latest" class="card result">
      <text class="result-title">克隆完成</text>
      <image :src="latest.imageUrl" class="result-img" mode="widthFix" @tap="previewImage(latest.imageUrl)" />
      <text v-if="latest.videoUrl" class="result-link" @tap="playVideo(latest.videoUrl)">查看拍摄视频</text>
      <view class="result-actions">
        <view class="btn-ghost result-btn" @tap="useForHuman(latest)">用于生成数字人</view>
        <view class="btn-primary result-btn" @tap="download(latest.imageUrl)">下载形象照</view>
      </view>
    </view>

    <view class="section-title">我的数字形象</view>
    <view v-if="avatars.length" class="avatar-grid">
      <view v-for="a in avatars" :key="a.id" class="avatar-card card">
        <image :src="a.imageUrl" class="avatar-img" mode="aspectFill" @tap="previewImage(a.imageUrl)" />
        <view class="avatar-foot">
          <text class="avatar-name">{{ a.name }}</text>
          <text class="avatar-del" @tap.stop="remove(a)">删除</text>
        </view>
        <view class="use-btn" @tap="useForHuman(a)">用于数字人</view>
      </view>
    </view>
    <view v-else class="empty"><Icon name="user" :size="38" /><text class="muted">还没有数字形象，上传视频开始克隆</text></view>

    <!-- 视频拍摄要求面板 -->
    <view v-if="guideVisible" class="mask" @tap="closeGuide">
      <view class="sheet" @tap.stop>
        <text class="sheet-title">视频拍摄要求</text>
        <text class="sheet-sub">请在安静的环境下，保持镜头平视，吐字清晰的录制</text>

        <view class="samples">
          <view v-for="s in samples" :key="s.key" class="sample">
            <view class="figure" :class="s.figure">
              <view class="body" />
              <view class="head" />
              <view v-if="s.figure === 'multi'" class="head head2" />
              <view v-if="s.figure === 'covered'" class="hand" />
            </view>
            <view class="badge" :class="s.ok ? 'yes' : 'no'">{{ s.ok ? '✓' : '✕' }}</view>
          </view>
        </view>

        <view class="rules">
          <view v-for="r in rules" :key="r" class="rule">
            <text class="star">*</text><text class="rule-text">{{ r }}</text>
          </view>
        </view>

        <button class="sheet-btn" @tap="pickVideo">立即上传</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { ApiError } from '../../api/request'
import { createDigitalAvatar, deleteDigitalAvatar, listDigitalAvatars, uploadFile } from '../../api/app'
import type { DigitalAvatar } from '../../api/types'

/* 与后端 app/api/digital.py 的拍摄规范保持一致 */
const MAX_BYTES = 300 * 1024 * 1024
const MIN_SECONDS = 30
const MAX_SECONDS = 6 * 60
const MIN_SHORT_EDGE = 360
const MAX_LONG_EDGE = 3840

const RULES = [
  '视频要求：',
  '不要使用有多人的视频',
  '分辨率不低于 360p，且不高于 4K',
  '视频格式要求为 MP4/MOV，视频大小低于 300M',
  '不要遮挡面部，确保人脸不出屏幕，并使面部宽度占整体画面宽度的 1/4 以上',
  '视频长度不少于 30 秒，且不超过 6 分钟，可全程朗读“123”口令或自由说话'
]

const samples = [
  { key: 'side', figure: 'side', ok: false },
  { key: 'multi', figure: 'multi', ok: false },
  { key: 'covered', figure: 'covered', ok: false },
  { key: 'front', figure: 'front', ok: true }
]
const rules = RULES

const name = ref('')
const fileKey = ref('')
const preview = ref('')
const fileName = ref('')
const videoMeta = ref('')
const guideVisible = ref(false)
const cloning = ref(false)
const avatars = ref<DigitalAvatar[]>([])
const latest = ref<DigitalAvatar | null>(null)

const fileMeta = computed(() => [fileName.value, videoMeta.value].filter(Boolean).join(' · '))

onShow(load)

async function load() {
  try { avatars.value = await listDigitalAvatars() } catch { /* ignore */ }
}
function goBack() { uni.navigateBack() }
function previewImage(url: string) { uni.previewImage({ urls: [url], current: url }) }

function openGuide() { guideVisible.value = true }
function closeGuide() { guideVisible.value = false }
function onUploadTap() { if (!preview.value) openGuide() }

function pickVideo() {
  guideVisible.value = false
  uni.chooseVideo({
    sourceType: ['album', 'camera'],
    extension: ['mp4', 'mov'],
    compressed: false,
    success: (res) => { void acceptVideo(res) }
  })
}

function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

async function acceptVideo(res: UniApp.ChooseVideoSuccess) {
  const size = Number(res.size) || 0
  if (size > MAX_BYTES) { uni.showToast({ icon: 'none', title: '视频大小不能超过 300M' }); return }
  const duration = Math.round(Number(res.duration) || 0)
  if (duration && (duration < MIN_SECONDS || duration > MAX_SECONDS)) {
    uni.showToast({ icon: 'none', title: '视频时长需在 30 秒至 6 分钟之间' })
    return
  }
  const width = Number(res.width) || 0
  const height = Number(res.height) || 0
  if (width && height) {
    const shortEdge = Math.min(width, height)
    const longEdge = Math.max(width, height)
    if (shortEdge < MIN_SHORT_EDGE || longEdge > MAX_LONG_EDGE) {
      uni.showToast({ icon: 'none', title: '视频分辨率需介于 360p 与 4K 之间' })
      return
    }
  }

  preview.value = res.tempFilePath
  fileName.value = res.name || '人物拍摄视频.mp4'
  videoMeta.value = [
    width && height ? `${width}×${height}` : '',
    duration ? formatDuration(duration) : ''
  ].filter(Boolean).join(' · ')

  uni.showLoading({ title: '上传中…' })
  try {
    const up = await uploadFile(res.tempFilePath)
    fileKey.value = up.fileKey
  } catch {
    preview.value = ''
    fileName.value = ''
    videoMeta.value = ''
    fileKey.value = ''
    uni.showToast({ icon: 'none', title: '上传失败' })
  } finally { uni.hideLoading() }
}

async function submit() {
  if (!fileKey.value) { uni.showToast({ icon: 'none', title: '请先上传人物视频' }); return }
  if (!name.value.trim()) { uni.showToast({ icon: 'none', title: '请输入形象名称' }); return }
  cloning.value = true
  try {
    const avatar = await createDigitalAvatar(name.value.trim(), fileKey.value)
    latest.value = avatar
    await load()
    uni.showToast({ icon: 'none', title: '形象克隆完成' })
  } catch (e) {
    uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '克隆失败' })
  } finally { cloning.value = false }
}

function useForHuman(a: DigitalAvatar) {
  uni.navigateTo({ url: `/pages/digital/human?avatarId=${a.id}` })
}

function playVideo(url: string) {
  // #ifdef H5
  window.open(url, '_blank')
  // #endif
  // #ifndef H5
  if (typeof (uni as any).previewMedia === 'function') {
    (uni as any).previewMedia({ sources: [{ url, type: 'video' }] })
  } else {
    uni.showToast({ icon: 'none', title: '请长按下载或到素材中查看' })
  }
  // #endif
}

function remove(a: DigitalAvatar) {
  uni.showModal({
    title: '删除形象', content: '删除后不可恢复，确定删除？', confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteDigitalAvatar(a.id)
        if (latest.value?.id === a.id) latest.value = null
        await load()
      } catch (e) {
        uni.showToast({ icon: 'none', title: e instanceof ApiError ? e.message : '删除失败' })
      }
    }
  })
}

function download(url: string) {
  uni.showLoading({ title: '下载中…' })
  // #ifdef H5
  fetch(url).then((r) => r.blob()).then((blob) => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `avatar-${Date.now()}.png`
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
      uni.saveImageToPhotosAlbum({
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
.panel { padding: 16px; background: rgba(20, 27, 42, .78); }
.panel-title { font-size: 14px; font-weight: 600; display: block; }
.panel-desc { font-size: 11px; color: #8b97ab; display: block; margin: 8px 0 12px; line-height: 1.6; }
.upload {
  height: 190px; border-radius: 14px; border: 1px dashed rgba(120,170,210,.45);
  background: rgba(47,224,168,.04); display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 8px; overflow: hidden;
}
.upload-video { width: 100%; height: 100%; background: #000; }
.upload-text { font-size: 12px; color: #8b97ab; }
.upload-hint { font-size: 10.5px; color: #66748a; }
.upload-meta { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 10px; }
.meta-text { flex: 1; font-size: 11px; color: #9aa7ba; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.meta-change { font-size: 11px; color: #2fe0a8; }
.guide-link { margin-top: 8px; font-size: 11px; color: #7f93aa; }
.input { height: 42px; margin-top: 12px; padding: 0 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.primary { margin-top: 14px; height: 44px; line-height: 44px; border-radius: 999px; background: linear-gradient(95deg,#36e6b0,#2ecbc0); color: #05231b; font-weight: 700; font-size: 14px; }
.primary[disabled] { opacity: .6; }
.result { margin-top: 14px; padding: 16px; background: rgba(20, 27, 42, .78); }
.result-title { font-size: 14px; font-weight: 600; display: block; margin-bottom: 10px; }
.result-img { width: 100%; border-radius: 12px; }
.result-link { display: block; margin-top: 10px; font-size: 11.5px; color: #2fe0a8; }
.result-actions { display: flex; gap: 10px; margin-top: 12px; }
.result-btn { flex: 1; height: 40px; line-height: 40px; text-align: center; border-radius: 999px; font-size: 12.5px; }
.avatar-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.avatar-card { overflow: hidden; background: rgba(20, 27, 42, .78); }
.avatar-img { width: 100%; height: 170px; display: block; }
.avatar-foot { display: flex; align-items: center; justify-content: space-between; padding: 8px 10px 0; }
.avatar-name { font-size: 12px; color: #eef3f8; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.avatar-del { font-size: 11px; color: #ff8a8a; }
.use-btn { margin: 8px 10px 10px; height: 30px; line-height: 30px; text-align: center; border-radius: 999px; background: rgba(47,224,168,.14); color: #2fe0a8; font-size: 11.5px; }
.empty { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 50px 0; }

/* 视频拍摄要求面板 */
.mask { position: fixed; left: 0; right: 0; top: 0; bottom: 0; z-index: 999; background: rgba(0,0,0,.5); display: flex; align-items: flex-end; }
.sheet {
  width: 100%; max-height: 88vh; overflow-y: auto; box-sizing: border-box;
  padding: 26px 20px 28px; background: #fff; color: #1f2937;
  border-radius: 20px 20px 0 0; animation: sheet-up .22s ease-out;
}
@keyframes sheet-up { from { transform: translateY(28px); opacity: .4; } to { transform: translateY(0); opacity: 1; } }
.sheet-title { display: block; text-align: center; font-size: 20px; font-weight: 600; color: #2f6cf6; letter-spacing: 1px; }
.sheet-sub { display: block; margin-top: 18px; font-size: 14px; font-weight: 700; line-height: 1.7; color: #1f2937; }
.samples { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; max-width: 360px; margin: 16px auto 20px; }
.sample { position: relative; aspect-ratio: 3 / 4; border-radius: 10px; overflow: hidden; background: #eceef2; }
.figure { position: relative; width: 100%; height: 100%; background: linear-gradient(180deg,#f6f7f9,#e3e6eb); }
.head { position: absolute; left: 50%; top: 15%; width: 34%; height: 34%; transform: translateX(-50%); border-radius: 50%; background: #8d939c; }
.body { position: absolute; left: 50%; bottom: -4%; width: 72%; height: 42%; transform: translateX(-50%); border-radius: 46% 46% 0 0; background: #8d939c; }
.figure.side .head { left: 66%; width: 25%; height: 32%; }
.figure.multi .head { left: 30%; width: 28%; height: 30%; }
.figure.multi .head2 { left: 70%; top: 22%; width: 26%; height: 28%; border-radius: 50%; }
.figure.covered .hand { position: absolute; left: 36%; top: 30%; width: 34%; height: 14%; border-radius: 5px; background: #6d737c; transform: rotate(-14deg); }
.figure.front .head { top: 13%; width: 40%; height: 38%; }
.badge { position: absolute; right: 6px; bottom: 6px; width: 22px; height: 22px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 700; color: #fff; }
.badge.no { background: #f0453a; }
.badge.yes { background: #21c07a; }
.rules { display: flex; flex-direction: column; gap: 8px; }
.rule { display: flex; align-items: flex-start; font-size: 13px; line-height: 1.75; color: #6b7280; }
.star { color: #ff7043; margin-right: 4px; }
.rule-text { flex: 1; }
.sheet-btn { margin-top: 26px; width: 100%; height: 50px; line-height: 50px; border-radius: 999px; background: #2f6cf6; color: #fff; font-size: 16px; font-weight: 600; }
</style>
