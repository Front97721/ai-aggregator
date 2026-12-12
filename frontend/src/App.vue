<script setup lang="ts">
import { onHide, onShow } from '@dcloudio/uni-app'
onShow(() => { uni.$aiPageHidden = false })
onHide(() => { uni.$aiPageHidden = true })
</script>

<template>
  <slot />
</template>

<style>
page { background: #f7f7f7; font-family: -apple-system, "PingFang SC", sans-serif; }
</style>
