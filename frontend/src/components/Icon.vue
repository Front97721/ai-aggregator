<script setup lang="ts">
import { computed } from 'vue'
import { ICONS, ICONS_TEAL } from './icons'

const props = withDefaults(
  defineProps<{ name: string; size?: number; active?: boolean }>(),
  { size: 22, active: false }
)
const src = computed(() => (props.active ? ICONS_TEAL[props.name] : ICONS[props.name]) || ICONS.sparkle)
const style = computed(() => ({
  width: props.size + 'px',
  height: props.size + 'px',
  backgroundImage: `url("${src.value}")`
}))
</script>

<template>
  <!-- 用 CSS 背景图而非 <image>：uni-app 会规范化 image 的 src，data URI 会被改写 -->
  <view class="ai-icon" :style="style" />
</template>

<style scoped>
.ai-icon {
  display: block; flex-shrink: 0;
  background-repeat: no-repeat;
  background-position: center;
  background-size: contain;
}
</style>
