<template>
  <view class="home">
    <view class="header">
      <text class="title">AI 能力聚合</text>
      <text class="subtitle">一个入口，汇聚常用 AI 能力</text>
    </view>
    <view class="grid">
      <view
        v-for="item in abilities"
        :key="item.capability"
        class="card"
        @tap="go(item)"
      >
        <text class="icon">{{ item.icon }}</text>
        <text class="name">{{ item.name }}</text>
        <text class="desc">{{ item.desc }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
interface Ability {
  capability: string
  name: string
  desc: string
  icon: string
  page: string
}
const abilities: Ability[] = [
  { capability: 'text.chat', name: 'AI 对话', desc: '问答 / 写作', icon: '聊', page: '/pages/chat/chat' },
  { capability: 'image.text2img', name: '文生图', desc: '描述生成图片', icon: '图', page: '/pages/task/task?capability=image.text2img' },
  { capability: 'document.pdf_qa', name: '文档问答', desc: 'PDF 内容提问', icon: '文', page: '/pages/task/task?capability=document.pdf_qa' },
  { capability: 'audio.asr', name: '语音转文字', desc: '音频转文本', icon: '音', page: '/pages/task/task?capability=audio.asr' },
  { capability: 'document.ppt_gen', name: '生成 PPT', desc: '主题一键成稿', icon: 'P', page: '/pages/task/task?capability=document.ppt_gen' }
]

function go(item: Ability) {
  if (item.capability === 'text.chat') {
    uni.switchTab({ url: item.page })
  } else {
    uni.navigateTo({ url: item.page })
  }
}
</script>

<style scoped>
.home { padding: 20px 16px; }
.header { margin-bottom: 20px; }
.title { font-size: 22px; font-weight: 500; display: block; }
.subtitle { font-size: 13px; color: #888; margin-top: 6px; display: block; }
.grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
.card { background: #fff; border-radius: 12px; padding: 16px; display: flex; flex-direction: column; min-height: 110px; }
.icon { width: 36px; height: 36px; border-radius: 9px; background: #e8f2ff; color: #1677ff; font-size: 18px; display: flex; align-items: center; justify-content: center; }
.name { font-size: 15px; font-weight: 500; margin-top: 10px; }
.desc { font-size: 12px; color: #999; margin-top: 4px; }
</style>
