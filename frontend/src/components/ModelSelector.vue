<template>
  <view class="model-selector">
    <view class="label">选择模型</view>
    <view class="models">
      <view
        v-for="m in models"
        :key="m.id"
        class="model-item"
        :class="{ active: selectedId === m.id, disabled: !m.available }"
        @tap="onSelect(m)"
      >
        <view class="row">
          <text class="name">{{ m.displayName }}</text>
          <text class="cost" :class="'cost-' + m.costTier">{{ costLabel(m.costTier) }}</text>
        </view>
        <text class="vendor">{{ m.vendor }} · {{ speedLabel(m.speedTier) }}</text>
        <text v-if="m.description" class="desc">{{ m.description }}</text>
        <text v-if="!m.available" class="reason">{{ m.availableReason }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import type { ModelItem } from '../api/types'

const props = defineProps<{
  models: ModelItem[]
  defaultId: string | null
  initialId?: string | null
}>()

const emit = defineEmits<{ change: [modelId: string | null] }>()
const selectedId = ref<string | null>(props.initialId || props.defaultId)

watch(
  () => [props.defaultId, props.initialId],
  () => {
    if (!selectedId.value) selectedId.value = props.defaultId
  }
)

function onSelect(m: ModelItem) {
  if (!m.available) {
    uni.showToast({ icon: 'none', title: m.availableReason || '该模型不可用' })
    return
  }
  selectedId.value = m.id
  emit('change', m.id)
}

function costLabel(tier: string) {
  return { low: '低消耗', medium: '中消耗', high: '高消耗' }[tier] || tier
}
function speedLabel(tier: string) {
  return { fast: '响应快', normal: '标准' }[tier] || tier
}

/** 供父组件读取当前选择的 modelId；用户未主动切换时返回 null 走默认路由。 */
defineExpose({ getModelId: () => selectedId.value })
</script>

<style scoped>
.model-selector { padding: 12px; }
.label { font-size: 14px; font-weight: 500; margin-bottom: 8px; }
.models { display: flex; flex-direction: column; gap: 8px; }
.model-item { border: 1px solid #e5e5e5; border-radius: 8px; padding: 10px 12px; }
.model-item.active { border-color: #1677ff; background: #f0f7ff; }
.model-item.disabled { opacity: 0.5; }
.row { display: flex; justify-content: space-between; align-items: center; }
.name { font-size: 14px; font-weight: 500; }
.cost { font-size: 12px; padding: 2px 6px; border-radius: 4px; }
.cost-low { color: #389e0d; background: #f6ffed; }
.cost-medium { color: #d46b08; background: #fff7e6; }
.cost-high { color: #cf1322; background: #fff1f0; }
.vendor, .desc { font-size: 12px; color: #888; margin-top: 4px; display: block; }
.reason { font-size: 12px; color: #cf1322; margin-top: 4px; display: block; }
</style>
