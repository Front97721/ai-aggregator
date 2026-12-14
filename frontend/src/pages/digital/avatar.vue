<template>
  <view class="page-shell">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">形象克隆</text>
    </view>

    <view class="card panel">
      <text class="panel-title">上传一张正面照片</text>
      <text class="panel-desc">真实模型会保留五官特征，生成可用于数字人视频的专业形象照。</text>

      <view class="upload" @tap="chooseImage">
        <image v-if="preview" :src="preview" class="upload-img" mode="aspectFill" />
        <template v-else>
          <Icon name="upload" :size="28" />
          <text class="upload-text">点击上传人物照片</text>
        </template>
      </view>

      <input v-model="name" class="input" placeholder="形象名称，例如：主播小灵" placeholder-style="color:#7a8799" :maxlength="30" />
      <button class="primary" :disabled="cloning" :loading="cloning" @tap="submit">
        {{ cloning ? '克隆中，约需 10 秒…' : '开始克隆形象' }}
      </button>
    </view>

    <view v-if="latest" class="card result">
      <text class="result-title">克隆完成</text>
      <image :src="latest.imageUrl" class="result-img" mode="widthFix" @tap="previewImage(latest.imageUrl)" />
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
    <view v-else class="empty"><Icon name="user" :size="38" /><text class="muted">还没有数字形象，上传照片开始克隆</text></view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { ApiError } from '../../api/request'
import { createDigitalAvatar, deleteDigitalAvatar, listDigitalAvatars, uploadFile } from '../../api/app'
import type { DigitalAvatar } from '../../api/types'

const name = ref('')
const fileKey = ref('')
const preview = ref('')
const cloning = ref(false)
const avatars = ref<DigitalAvatar[]>([])
const latest = ref<DigitalAvatar | null>(null)

onShow(load)

async function load() {
  try { avatars.value = await listDigitalAvatars() } catch { /* ignore */ }
}
function goBack() { uni.navigateBack() }
function previewImage(url: string) { uni.previewImage({ urls: [url], current: url }) }

function chooseImage() {
  uni.chooseImage({
    count: 1,
    success: async (res) => {
      uni.showLoading({ title: '上传中…' })
      try {
        const up = await uploadFile(res.tempFilePaths[0])
        fileKey.value = up.fileKey
        preview.value = up.url
      } catch {
        uni.showToast({ icon: 'none', title: '上传失败' })
      } finally { uni.hideLoading() }
    }
  })
}

async function submit() {
  if (!fileKey.value) { uni.showToast({ icon: 'none', title: '请先上传人物照片' }); return }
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
  if (typeof window !== 'undefined') {
    fetch(url).then((r) => r.blob()).then((blob) => {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `avatar-${Date.now()}.png`
      a.click()
      URL.revokeObjectURL(a.href)
      uni.showToast({ icon: 'none', title: '已开始下载' })
    }).catch(() => uni.showToast({ icon: 'none', title: '下载失败' }))
      .finally(() => uni.hideLoading())
    return
  }
  uni.downloadFile({
    url, success: (res) => {
      uni.saveImageToPhotosAlbum({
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
.panel { padding: 16px; background: rgba(20, 27, 42, .78); }
.panel-title { font-size: 14px; font-weight: 600; display: block; }
.panel-desc { font-size: 11px; color: #8b97ab; display: block; margin: 8px 0 12px; line-height: 1.6; }
.upload {
  height: 190px; border-radius: 14px; border: 1px dashed rgba(120,170,210,.45);
  background: rgba(47,224,168,.04); display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 8px; overflow: hidden;
}
.upload-img { width: 100%; height: 100%; }
.upload-text { font-size: 12px; color: #8b97ab; }
.input { height: 42px; margin-top: 12px; padding: 0 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.primary { margin-top: 14px; height: 44px; line-height: 44px; border-radius: 999px; background: linear-gradient(95deg,#36e6b0,#2ecbc0); color: #05231b; font-weight: 700; font-size: 14px; }
.primary[disabled] { opacity: .6; }
.result { margin-top: 14px; padding: 16px; background: rgba(20, 27, 42, .78); }
.result-title { font-size: 14px; font-weight: 600; display: block; margin-bottom: 10px; }
.result-img { width: 100%; border-radius: 12px; }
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
</style>
