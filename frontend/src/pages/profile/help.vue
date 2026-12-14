<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { listFeedback, submitFeedback } from '../../api/app'
import type { FeedbackItem } from '../../api/types'

const content = ref('')
const contact = ref('')
const items = ref<FeedbackItem[]>([])
const sending = ref(false)
onShow(load)

async function load() {
  try { items.value = await listFeedback() } catch { /* ignore */ }
}
function goBack() { uni.navigateBack() }
async function submit() {
  if (!content.value.trim()) { uni.showToast({ icon: 'none', title: '请描述你遇到的问题' }); return }
  sending.value = true
  try {
    await submitFeedback(content.value.trim(), contact.value.trim())
    content.value = ''
    contact.value = ''
    await load()
    uni.showToast({ icon: 'none', title: '已提交，感谢反馈' })
  } catch { uni.showToast({ icon: 'none', title: '提交失败' }) } finally { sending.value = false }
}
</script>

<template>
  <view class="page-shell sub-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">帮助与反馈</text>
    </view>

    <view class="faq card">
      <text class="faq-title">常见问题</text>
      <text class="faq-item">· 生成失败提示「配额不足」：到「支付管理」补充额度后可继续。</text>
      <text class="faq-item">· 视频生成较慢：任务在后台执行，可离开页面，稍后在「素材」查看。</text>
      <text class="faq-item">· 模型不可用：确认后端 .env 已配置 SILICONFLOW_API_KEY，且密钥未过期。</text>
    </view>

    <view class="form card">
      <text class="form-title">提交反馈</text>
      <textarea v-model="content" class="form-content" placeholder="描述你遇到的问题或建议" placeholder-style="color:#7a8799" :maxlength="2000" />
      <input v-model="contact" class="form-contact" placeholder="联系方式（可选）" placeholder-style="color:#7a8799" :maxlength="120" />
      <view class="btn-primary form-btn" :class="{ disabled: sending }" @tap="submit">{{ sending ? '提交中…' : '提交' }}</view>
    </view>

    <text class="section-title">我的反馈 {{ items.length }} 条</text>
    <view v-for="f in items" :key="f.id" class="fb card">
      <text class="fb-content">{{ f.content }}</text>
      <view class="between fb-foot">
        <text class="muted">{{ f.contact || '未留联系方式' }}</text>
        <text class="muted">{{ f.createdAt ? f.createdAt.replace('T', ' ').slice(0, 16) : '' }}</text>
      </view>
    </view>
  </view>
</template>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.faq { padding: 14px; background: rgba(20, 27, 42, .78); display: flex; flex-direction: column; gap: 8px; }
.faq-title { font-size: 13px; font-weight: 600; }
.faq-item { font-size: 11.5px; color: #9aa7ba; line-height: 1.6; }
.form { padding: 14px; margin-top: 12px; background: rgba(20, 27, 42, .78); }
.form-title { font-size: 13px; font-weight: 600; }
.form-content { width: 100%; min-height: 100px; margin-top: 10px; padding: 10px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.form-contact { height: 38px; margin-top: 10px; padding: 0 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.form-btn { margin-top: 12px; height: 40px; line-height: 40px; }
.form-btn.disabled { opacity: .6; }
.fb { padding: 12px 14px; margin-bottom: 10px; background: rgba(20, 27, 42, .78); }
.fb-content { font-size: 12.5px; color: #dbe5f0; line-height: 1.6; display: block; white-space: pre-wrap; }
.fb-foot { margin-top: 8px; }
</style>
