<script setup lang="ts">
import { computed } from 'vue'
import Icon from './Icon.vue'

/** 自定义底部导航：中间凸起 AI 按钮，原生 tabBar 无法还原该形态，故各页面自行引入。 */
const props = defineProps<{ current: string }>()

interface TabItem { key: string; label: string; icon: string; url: string }
const tabs: TabItem[] = [
  { key: 'create', label: '创作', icon: 'home', url: '/pages/create/create' },
  { key: 'tools', label: '工具', icon: 'tool', url: '/pages/tools/tools' },
  { key: 'assistant', label: 'AI 助手', icon: 'sparkle', url: '/pages/assistant/assistant' },
  { key: 'assets', label: '素材', icon: 'folder', url: '/pages/assets/assets' },
  { key: 'profile', label: '我的', icon: 'user', url: '/pages/profile/profile' }
]

const normalTabs = computed(() => tabs.filter(t => t.key !== 'assistant'))

function go(tab: TabItem) {
  if (tab.key === props.current) return
  uni.redirectTo({ url: tab.url })
}
</script>

<template>
  <view class="tabbar">
    <template v-for="(tab, i) in normalTabs" :key="tab.key">
      <view class="tab-item" :class="{ active: current === tab.key }" @tap="go(tab)">
        <Icon :name="tab.icon" :size="22" :active="current === tab.key" />
        <text class="tab-label">{{ tab.label }}</text>
      </view>
      <view v-if="i === 1" class="tab-item fab-slot" @tap="go(tabs[2])">
        <view class="fab" :class="{ 'fab-active': current === 'assistant' }">
          <view class="fab-halo" aria-hidden="true"></view>
          <text class="fab-text">AI</text>
        </view>
        <text class="tab-label" :class="{ 'label-active': current === 'assistant' }">AI 助手</text>
      </view>
    </template>
  </view>
</template>

<style scoped>
.tabbar {
  position: fixed; left: 0; right: 0; bottom: 0; z-index: 100;
  height: 64px; display: flex; align-items: stretch;
  background: rgba(10, 14, 24, .97);
  border-top: 1px solid rgba(255, 255, 255, .07);
  padding-bottom: env(safe-area-inset-bottom);
  box-sizing: content-box;
}
.tab-item {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 4px;
}
.tab-label { font-size: 10px; color: #7d8a9e; line-height: 1.2; }
.label-active { color: #2fe0a8; }
.fab-slot { position: relative; }
.fab {
  position: relative; isolation: isolate;
  width: 50px; height: 50px; border-radius: 50%; margin-top: -26px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(140deg, #3ce9b4, #1fb8c9);
  box-shadow: 0 6px 18px rgba(47, 224, 168, .35);
  border: 3px solid #0a0e18;
}
.fab-active { box-shadow: 0 6px 24px rgba(47, 224, 168, .65); }
.fab-text { position: relative; z-index: 1; color: #05231b; font-size: 17px; font-weight: 800; letter-spacing: -1px; }

/* 呼吸光晕：只动 transform / opacity，不参与布局，避免抖动与重排 */
.fab-halo {
  position: absolute; left: -12px; right: -12px; top: -12px; bottom: -12px;
  border-radius: 50%; pointer-events: none;
  background: radial-gradient(circle, rgba(60, 233, 180, .38) 0%, rgba(47, 224, 168, .22) 46%, rgba(47, 224, 168, 0) 72%);
  animation: fab-halo-breathe 3.2s ease-in-out infinite;
  will-change: transform, opacity;
}
.fab-active .fab-halo {
  left: -18px; right: -18px; top: -18px; bottom: -18px;
  background: radial-gradient(circle, rgba(60, 233, 180, .55) 0%, rgba(47, 224, 168, .3) 48%, rgba(47, 224, 168, 0) 74%);
  animation-duration: 2.1s;
}
@keyframes fab-halo-breathe {
  0%, 100% { transform: scale(.9); opacity: .55; }
  50% { transform: scale(1.06); opacity: 1; }
}
@media (prefers-reduced-motion: reduce) {
  .fab-halo, .fab-active .fab-halo { animation: none; opacity: .8; }
}
</style>
