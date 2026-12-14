<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { listModelPrefs, saveModelPref } from '../../api/app'
import { getModelsCached } from '../../api/request'
import type { ModelPrefItem } from '../../api/types'

const items = ref<ModelPrefItem[]>([])
const loading = ref(false)
onShow(load)

async function load() {
  loading.value = true
  try { items.value = await listModelPrefs() } catch { /* ignore */ } finally { loading.value = false }
}
function goBack() { uni.navigateBack() }

async function choose(item: ModelPrefItem) {
  try {
    const list = await getModelsCached(item.capability, true)
    if (!list.models.length) { uni.showToast({ icon: 'none', title: '该能力暂无可用模型' }); return }
    uni.showActionSheet({
      itemList: list.models.map((m) => `${m.displayName}${m.available ? '' : '（不可用）'}`),
      success: async (res) => {
        const model = list.models[res.tapIndex]
        if (!model.available) { uni.showToast({ icon: 'none', title: model.availableReason || '模型不可用' }); return }
        await saveModelPref(item.capability, model.id)
        item.modelId = model.id
        uni.showToast({ icon: 'none', title: '已保存偏好' })
      }
    })
  } catch { uni.showToast({ icon: 'none', title: '加载模型失败' }) }
}
</script>

<template>
  <view class="page-shell sub-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">模型偏好</text>
    </view>
    <text class="tip">为每个能力选择默认模型，生成与对话时会优先使用。</text>

    <view class="list card">
      <view v-for="(item, i) in items" :key="item.capability" class="row" :class="{ 'no-line': i === items.length - 1 }" @tap="choose(item)">
        <view class="row-left">
          <text class="cap-name">{{ item.name }}</text>
          <text class="cap-id">{{ item.capability }}</text>
        </view>
        <view class="row-right">
          <text class="model-id">{{ item.modelId || '默认模型' }}</text>
          <Icon name="chevron" :size="15" />
        </view>
      </view>
    </view>
    <text v-if="loading" class="muted">加载中…</text>
  </view>
</template>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.tip { display: block; font-size: 11px; color: #8b97ab; margin-bottom: 12px; }
.list { padding: 0 14px; background: rgba(20, 27, 42, .78); }
.row { display: flex; align-items: center; justify-content: space-between; padding: 14px 0; border-bottom: 1px solid rgba(255,255,255,.06); }
.row.no-line { border-bottom: none; }
.row-left { display: flex; flex-direction: column; gap: 4px; }
.cap-name { font-size: 13.5px; color: #eef3f8; }
.cap-id { font-size: 10px; color: #6f7c90; }
.row-right { display: flex; align-items: center; gap: 8px; }
.model-id { font-size: 11px; color: #2fe0a8; max-width: 150px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
</style>
