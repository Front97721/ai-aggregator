<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { addPromptFavorite, listPromptFavorites, removePromptFavorite } from '../../api/app'
import type { PromptFavorite } from '../../api/types'

const items = ref<PromptFavorite[]>([])
const content = ref('')
const title = ref('')
const adding = ref(false)
onShow(load)

async function load() {
  try { items.value = await listPromptFavorites() } catch { /* ignore */ }
}
function goBack() { uni.navigateBack() }
function useForImage(text: string) {
  uni.navigateTo({ url: '/pages/task/task?capability=image.text2img&prompt=' + encodeURIComponent(text) })
}
function copy(text: string) {
  uni.setClipboardData({ data: text, success: () => uni.showToast({ icon: 'none', title: '已复制' }) })
}
async function save() {
  if (!content.value.trim()) { uni.showToast({ icon: 'none', title: '请输入提示词' }); return }
  adding.value = true
  try {
    await addPromptFavorite(content.value.trim(), title.value.trim())
    content.value = ''
    title.value = ''
    await load()
    uni.showToast({ icon: 'none', title: '已收藏' })
  } catch { uni.showToast({ icon: 'none', title: '保存失败' }) } finally { adding.value = false }
}
function remove(item: PromptFavorite) {
  uni.showModal({
    title: '删除收藏', content: '确定删除这条提示词？', confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      try { await removePromptFavorite(item.id); await load() } catch { /* ignore */ }
    }
  })
}
</script>

<template>
  <view class="page-shell sub-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">提示词收藏</text>
    </view>

    <view class="add card">
      <input v-model="title" class="add-title" placeholder="标题（可选）" placeholder-style="color:#7a8799" :maxlength="30" />
      <textarea v-model="content" class="add-content" placeholder="粘贴或输入想收藏的提示词" placeholder-style="color:#7a8799" :maxlength="2000" />
      <view class="btn-primary add-btn" :class="{ disabled: adding }" @tap="save">{{ adding ? '保存中…' : '收藏' }}</view>
    </view>

    <text class="section-title">已收藏 {{ items.length }} 条</text>
    <view v-for="item in items" :key="item.id" class="prompt card">
      <view class="between prompt-head">
        <text class="prompt-title">{{ item.title || '未命名提示词' }}</text>
        <text class="prompt-time">{{ item.createdAt ? item.createdAt.replace('T', ' ').slice(0, 10) : '' }}</text>
      </view>
      <text class="prompt-content" selectable>{{ item.content }}</text>
      <view class="prompt-actions">
        <view class="prompt-btn" @tap="copy(item.content)"><Icon name="copy" :size="14" /><text>复制</text></view>
        <view class="prompt-btn" @tap="useForImage(item.content)">
          <Icon name="image" :size="14" /><text>用于文生图</text>
        </view>
        <text class="prompt-del" @tap="remove(item)">删除</text>
      </view>
    </view>

    <view v-if="!items.length" class="empty"><text class="muted">还没有收藏，输入一条试试</text></view>
  </view>
</template>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.add { padding: 14px; background: rgba(20, 27, 42, .78); }
.add-title { height: 38px; font-size: 13px; padding: 0 12px; box-sizing: border-box; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.add-content { width: 100%; min-height: 90px; margin-top: 10px; padding: 10px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.add-btn { margin-top: 12px; height: 40px; line-height: 40px; }
.add-btn.disabled { opacity: .6; }
.prompt { padding: 14px; margin-bottom: 12px; background: rgba(20, 27, 42, .78); }
.prompt-head { margin-bottom: 8px; }
.prompt-title { font-size: 13px; font-weight: 600; }
.prompt-time { font-size: 10px; color: #8b97ab; }
.prompt-content { font-size: 12.5px; line-height: 1.7; color: #c6d2e0; display: block; white-space: pre-wrap; }
.prompt-actions { display: flex; align-items: center; gap: 10px; margin-top: 12px; flex-wrap: wrap; }
.prompt-btn { display: flex; align-items: center; gap: 5px; padding: 6px 11px; border: 1px solid rgba(255,255,255,.14); border-radius: 999px; font-size: 11px; color: #c6d2e0; }
.prompt-del { margin-left: auto; font-size: 11px; color: #ff8a8a; }
.empty { text-align: center; padding: 40px 0; }
</style>
