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
.model-selector { padding: 0; margin-top: 16px; }
.label { font-size: 13px; font-weight: 600; margin-bottom: 10px; display: block; }
.models { display: flex; flex-direction: column; gap: 10px; }
.model-item {
  border: 1px solid rgba(255, 255, 255, .1); border-radius: 14px; padding: 12px 14px;
  background: rgba(23, 31, 47, .8);
}
.model-item.active { border-color: rgba(47, 224, 168, .6); background: rgba(47, 224, 168, .1); }
.model-item.disabled { opacity: .45; }
.row { display: flex; justify-content: space-between; align-items: center; }
.name { font-size: 14px; font-weight: 600; }
.cost { font-size: 11px; padding: 3px 8px; border-radius: 6px; }
.cost-low { color: #2fe0a8; background: rgba(47, 224, 168, .14); }
.cost-medium { color: #ffc069; background: rgba(255, 192, 105, .14); }
.cost-high { color: #ff8a8a; background: rgba(255, 138, 138, .14); }
.vendor, .desc { font-size: 12px; color: #8b97ab; margin-top: 4px; display: block; }
.reason { font-size: 12px; color: #ff9b9b; margin-top: 4px; display: block; }
</style>
