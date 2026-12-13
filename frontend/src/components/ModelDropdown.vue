<script setup lang="ts">
/**
 * 下拉式模型选择器：模型名 + 配额倍率 + 运营标签 + 选中打勾 + 配置自定义模型。
 * 数据源 GET /models（配置驱动），自定义模型走后端动态路由到硅基流动。
 */
import { computed, onMounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import {
  getProviderStatus, getRemoteModels, getCustomModelIds, addCustomModel,
  removeCustomModel, customModelToItem, isValidModelId, friendlyError
} from '../api/models'
import type { ModelItem, ProviderStatus } from '../api/types'

const props = withDefaults(defineProps<{
  models: ModelItem[]
  defaultId?: string | null
  initialId?: string | null
  capability?: string
  compact?: boolean
}>(), { defaultId: null, initialId: null, capability: 'text.chat', compact: false })

const emit = defineEmits<{ change: [modelId: string | null] }>()
const open = ref(false)
const showCustom = ref(false)
const touched = ref(false)
const status = ref<ProviderStatus | null>(null)
const customs = ref<string[]>(getCustomModelIds())
const customId = ref('')
const remoteList = ref<string[]>([])
const remoteLoading = ref(false)
const selectedId = ref<string | null>(props.initialId || props.defaultId)

const allowCustom = computed(() => props.capability === 'text.chat')
const configured = computed(() => status.value?.siliconflow.configured ?? false)
const items = computed<ModelItem[]>(() => [
  ...props.models,
  ...(allowCustom.value ? customs.value.map((id) => customModelToItem(id, configured.value)) : [])
])
const current = computed<ModelItem | undefined>(() =>
  items.value.find((m) => m.id === selectedId.value)
  || items.value.find((m) => m.id === props.defaultId)
  || items.value.find((m) => m.available)
  || items.value[0]
)
const statusHint = computed(() => status.value?.siliconflow.hint || '正在检查模型服务…')
const maskedKey = computed(() => status.value?.siliconflow.maskedKey || '')

watch(() => props.defaultId, (v) => { if (!selectedId.value && v) selectedId.value = v })
watch(() => props.initialId, (v) => {
  // 模型偏好异步返回；用户未手动选过则采用偏好项
  if (!touched.value && v && items.value.some((m) => m.id === v && m.available)) {
    selectedId.value = v
    emit('change', v)
  }
})

onMounted(() => {
  getProviderStatus().then((s) => { status.value = s }).catch(() => {})
})

function rateText(m: ModelItem): string {
  if (m.priceMultiplier !== null && m.priceMultiplier !== undefined) {
    return m.priceMultiplier.toFixed(2) + 'x'
  }
  return { low: '低消耗', medium: '中消耗', high: '高消耗' }[m.costTier] || ''
}
function tagClass(tag: string): string {
  if (tag === '限时免费') return 'tag-free'
  if (tag === '订阅优先') return 'tag-sub'
  if (tag === '夜间限时') return 'tag-night'
  return 'tag-custom'
}
function choose(m: ModelItem) {
  if (!m.available) {
    uni.showToast({ icon: 'none', title: m.availableReason || '该模型不可用' })
    return
  }
  touched.value = true
  selectedId.value = m.id
  open.value = false
  emit('change', m.id)
}
function openCustom() {
  open.value = false
  showCustom.value = true
}
async function loadRemote() {
  remoteLoading.value = true
  try {
    const r = await getRemoteModels()
    remoteList.value = r.models
    uni.showToast({ icon: 'none', title: `已拉取 ${r.models.length} 个线上模型` })
  } catch (e) {
    uni.showToast({ icon: 'none', title: friendlyError(e) })
  } finally {
    remoteLoading.value = false
  }
}
function saveCustom() {
  const id = customId.value.trim()
  if (!isValidModelId(id)) {
    uni.showToast({ icon: 'none', title: '格式应为 厂商/模型名，如 Qwen/Qwen3-8B' })
    return
  }
  customs.value = addCustomModel(id)
  customId.value = ''
  showCustom.value = false
  if (!configured.value) {
    uni.showToast({ icon: 'none', title: '已保存，配置密钥后可真实调用' })
    return
  }
  touched.value = true
  selectedId.value = id
  emit('change', id)
}
function delCustom(id: string) {
  customs.value = removeCustomModel(id)
  if (selectedId.value === id) {
    selectedId.value = props.defaultId
    emit('change', props.defaultId)
  }
}

defineExpose({ getModelId: () => selectedId.value })
</script>

<template>
  <view class="dropdown" :class="{ compact }">
    <text v-if="!compact" class="label">选择模型</text>
    <view class="trigger" :class="{ 'trigger-open': open }" @tap="open = !open">
      <view class="trigger-left">
        <Icon name="sparkle" :size="compact ? 14 : 17" :active="true" />
        <text class="trigger-name">{{ current?.displayName || '默认模型' }}</text>
        <text v-if="current?.tag" class="tag" :class="tagClass(current.tag)">{{ current.tag }}</text>
      </view>
      <view class="trigger-right">
        <text v-if="current" class="rate">{{ rateText(current) }}</text>
        <view class="chevron" :class="{ 'chevron-open': open }"><Icon name="chevron" :size="14" /></view>
      </view>
    </view>

    <!-- 下拉浮层 -->
    <view v-if="open" class="mask" @tap="open = false" />
    <view v-if="open" class="panel">
      <view class="panel-head">
        <text class="panel-title">选择模型</text>
        <text class="panel-status">{{ statusHint }}</text>
        <text class="panel-key">{{ maskedKey ? '密钥 ' + maskedKey : '未配置密钥' }}</text>
      </view>
      <scroll-view scroll-y class="panel-list">
        <view
          v-for="m in items"
          :key="m.id"
          class="item"
          :class="{ 'item-active': selectedId === m.id, 'item-disabled': !m.available }"
          @tap="choose(m)"
        >
          <Icon :name="m.tag === '自定义' ? 'settings' : 'sparkle'" :size="16" />
          <view class="item-main">
            <view class="item-row">
              <text class="item-name">{{ m.displayName }}</text>
              <text v-if="m.tag" class="tag" :class="tagClass(m.tag)">{{ m.tag }}</text>
            </view>
            <text class="item-id">{{ m.id }}</text>
          </view>
          <text class="rate">{{ rateText(m) }}</text>
          <Icon v-if="selectedId === m.id" name="check" :size="15" :active="true" />
          <text v-else class="check-space" />
        </view>
      </scroll-view>
      <view v-if="allowCustom" class="panel-foot" @tap="openCustom">
        <Icon name="settings" :size="15" /><text>配置自定义模型</text>
      </view>
    </view>

    <!-- 自定义模型弹窗 -->
    <view v-if="showCustom" class="dialog-mask" @tap="showCustom = false" />
    <view v-if="showCustom" class="dialog">
      <text class="dialog-title">配置自定义模型</text>
      <text class="dialog-sub">填写硅基流动官方模型 ID，例如 deepseek-ai/DeepSeek-V3</text>
      <input
        v-model="customId" class="dialog-input" placeholder="厂商/模型名"
        placeholder-style="color:#7a8799" confirm-type="done" @confirm="saveCustom"
      />
      <view class="remote-btn" @tap="loadRemote">
        <Icon name="sort" :size="15" />
        <text>{{ remoteLoading ? '拉取中…' : '从硅基流动线上目录选择' }}</text>
      </view>
      <scroll-view v-if="remoteList.length" scroll-y class="remote-list">
        <view v-for="id in remoteList" :key="id" class="remote-item" @tap="customId = id">
          <text class="remote-id">{{ id }}</text>
          <Icon v-if="customId === id" name="check" :size="14" :active="true" />
        </view>
      </scroll-view>
      <view v-if="customs.length" class="saved">
        <text class="saved-label">已添加</text>
        <view v-for="id in customs" :key="id" class="saved-item">
          <text class="saved-id">{{ id }}</text>
          <text class="saved-del" @tap="delCustom(id)">删除</text>
        </view>
      </view>
      <view class="dialog-actions">
        <view class="dialog-btn ghost" @tap="showCustom = false"><text>取消</text></view>
        <view class="dialog-btn primary" @tap="saveCustom"><text>添加并选择</text></view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.dropdown { position: relative; margin-top: 16px; }
.dropdown.compact { margin-top: 0; }
.label { font-size: 13px; font-weight: 600; margin-bottom: 10px; display: block; }
.trigger {
  display: flex; align-items: center; justify-content: space-between;
  padding: 13px 14px; border-radius: 14px;
  background: rgba(23, 31, 47, .85); border: 1px solid rgba(255, 255, 255, .1);
}
.trigger-open { border-color: rgba(47, 224, 168, .55); }
.trigger-left, .trigger-right { display: flex; align-items: center; gap: 8px; }
.trigger-name { font-size: 14px; font-weight: 600; }
.rate { font-size: 12px; color: #a8b5c8; font-variant-numeric: tabular-nums; }
.chevron { display: flex; transform: rotate(90deg); opacity: .7; }
.chevron-open { transform: rotate(270deg); }
.tag { font-size: 10px; padding: 2px 6px; border-radius: 5px; white-space: nowrap; }
.tag-free { color: #ff8a8a; background: rgba(255, 100, 100, .16); }
.tag-sub { color: #e5b06a; border: 1px solid rgba(229, 176, 106, .5); }
.tag-night { color: #2fe0a8; background: rgba(47, 224, 168, .14); }
.tag-custom { color: #7fb0ff; background: rgba(90, 140, 255, .16); }

.mask, .dialog-mask { position: fixed; inset: 0; z-index: 200; background: rgba(4, 8, 15, .55); }
.panel {
  position: absolute; top: calc(100% + 8px); left: 0; z-index: 210;
  width: 84%; max-width: 310px; padding: 12px 10px 8px; box-sizing: border-box;
  background: #1b2333; border: 1px solid rgba(255, 255, 255, .12);
  border-radius: 16px; box-shadow: 0 18px 44px rgba(0, 0, 0, .55);
}
.compact .panel { top: calc(100% + 8px); }
.panel-head { padding: 2px 6px 10px; border-bottom: 1px solid rgba(255, 255, 255, .08); }
.panel-title { font-size: 13px; font-weight: 700; display: block; }
.panel-status { font-size: 10.5px; color: #8b97ab; display: block; margin-top: 4px; }
.panel-key { font-size: 10.5px; color: #2fe0a8; display: block; margin-top: 3px; }
.panel-list { max-height: 330px; padding: 6px 0; }
.item { display: flex; align-items: center; gap: 9px; padding: 10px 8px; border-radius: 10px; }
.item-active { background: rgba(255, 255, 255, .08); }
.item-disabled { opacity: .42; }
.item-main { flex: 1; min-width: 0; }
.item-row { display: flex; align-items: center; gap: 6px; }
.item-name { font-size: 13px; font-weight: 600; }
.item-id { font-size: 10px; color: #74839a; display: block; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.check-space { width: 15px; flex-shrink: 0; }
.panel-foot {
  display: flex; align-items: center; gap: 8px; padding: 11px 8px 5px;
  border-top: 1px solid rgba(255, 255, 255, .08); font-size: 12px; color: #c6d2e0;
}
.dialog-mask { z-index: 220; }
.dialog {
  position: fixed; left: 50%; top: 50%; transform: translate(-50%, -50%); z-index: 230;
  width: 86%; max-width: 360px; padding: 20px; box-sizing: border-box;
  background: #1b2333; border: 1px solid rgba(255, 255, 255, .14); border-radius: 18px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, .6);
}
.dialog-title { font-size: 16px; font-weight: 700; display: block; }
.dialog-sub { font-size: 11.5px; color: #8b97ab; display: block; margin: 8px 0 14px; line-height: 1.6; }
.dialog-input {
  height: 42px; padding: 0 12px; font-size: 13px; box-sizing: border-box;
  background: rgba(255, 255, 255, .05); border: 1px solid rgba(255, 255, 255, .14);
  border-radius: 10px;
}
.remote-btn {
  display: flex; align-items: center; gap: 7px; margin-top: 10px;
  font-size: 12px; color: #2fe0a8;
}
.remote-list { max-height: 150px; margin-top: 8px; }
.remote-item { display: flex; align-items: center; justify-content: space-between; padding: 7px 4px; }
.remote-id { font-size: 11px; color: #c6d2e0; }
.saved { margin-top: 12px; }
.saved-label { font-size: 11px; color: #8b97ab; }
.saved-item { display: flex; align-items: center; justify-content: space-between; padding: 5px 0; }
.saved-id { font-size: 11px; color: #a8b5c8; }
.saved-del { font-size: 11px; color: #ff8a8a; }
.dialog-actions { display: flex; gap: 10px; margin-top: 18px; }
.dialog-btn { flex: 1; height: 38px; line-height: 38px; text-align: center; border-radius: 999px; font-size: 13px; }
.dialog-btn.ghost { border: 1px solid rgba(255, 255, 255, .16); color: #c6d2e0; }
.dialog-btn.primary { background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b; font-weight: 700; }
</style>
