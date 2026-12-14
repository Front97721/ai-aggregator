<template>
  <view class="page-shell">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">声音克隆</text>
    </view>

    <view class="card panel">
      <text class="panel-title">上传参考音频</text>
      <text class="panel-desc">建议 5-20 秒清晰人声，并填写音频里实际说的文字，音色相似度会更高。</text>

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
    <view v-else class="empty"><Icon name="mic" :size="38" /><text class="muted">还没有克隆音色，上传音频开始克隆</text></view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { ApiError } from '../../api/request'
import { createDigitalVoice, deleteDigitalVoice, listDigitalVoices, uploadFile } from '../../api/app'
import type { DigitalVoice } from '../../api/types'

const name = ref('')
const refText = ref('')
const fileKey = ref('')
const fileName = ref('')
const cloning = ref(false)
const voices = ref<DigitalVoice[]>([])

onShow(load)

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
        fileKey.value = up.fileKey
        fileName.value = path.split('/').pop() || '参考音频'
      } catch {
        uni.showToast({ icon: 'none', title: '上传失败' })
      } finally { uni.hideLoading() }
    }
  })
}

async function submit() {
  if (!fileKey.value) { uni.showToast({ icon: 'none', title: '请先上传参考音频' }); return }
  if (!name.value.trim()) { uni.showToast({ icon: 'none', title: '请输入音色名称' }); return }
  if (!refText.value.trim()) { uni.showToast({ icon: 'none', title: '请填写参考音频文字' }); return }
  cloning.value = true
  try {
    await createDigitalVoice(name.value.trim(), fileKey.value, refText.value.trim())
    uni.showToast({ icon: 'none', title: '音色克隆成功' })
    fileKey.value = ''
    fileName.value = ''
    name.value = ''
    refText.value = ''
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
