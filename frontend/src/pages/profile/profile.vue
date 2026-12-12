<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'
import { currentUser, fetchMe, logout } from '../../api/auth'
import { getToken, redirectToLogin, request } from '../../api/request'
import type { AuthUser, QuotaResult } from '../../api/types'
import { TIER_LABEL, displayName } from '../../utils/validate'

interface MenuItem { label: string; icon: string; route?: string }
const menus: MenuItem[] = [
  { label: '订单记录', icon: 'order' },
  { label: '支付管理', icon: 'card' },
  { label: '提示词收藏', icon: 'star' },
  { label: '模型偏好', icon: 'sparkle', route: '/pages/task/task?capability=image.text2img' },
  { label: '帮助与反馈', icon: 'shield' },
  { label: '账号安全', icon: 'settings' }
]

/** MVP 五项能力初始额度合计，用于进度条计算。 */
const INITIAL_QUOTA = 1350
const user = ref<AuthUser | null>(currentUser())
const quotaTotal = ref<number | null>(null)
const nickname = computed(() => displayName(user.value))
const tierLabel = computed(() => TIER_LABEL[user.value?.tier || 'free'] || '免费版')
const progressWidth = computed(() => {
  if (quotaTotal.value === null) return '0%'
  return Math.max(0, Math.min(100, (quotaTotal.value / INITIAL_QUOTA) * 100)).toFixed(1) + '%'
})

onShow(() => {
  user.value = currentUser()
  if (!getToken()) { quotaTotal.value = null; return }
  // 服务端登录态为准：失效时由 request.ts 统一清态并跳登录页
  fetchMe().then((u) => { user.value = u }).catch(() => {})
  request<QuotaResult>({ url: '/me/quota' })
    .then((r) => { quotaTotal.value = r.quotas.reduce((sum, q) => sum + q.remaining, 0) })
    .catch(() => {})
})

function open(item: MenuItem) {
  if (item.route) { uni.navigateTo({ url: item.route }); return }
  toast(`${item.label}（框架占位）`)
}
function toast(title: string) {
  uni.showToast({ title, icon: 'none' })
}
function goLogin() {
  redirectToLogin()
}
function onLogout() {
  uni.showModal({
    title: '退出登录',
    content: '确定要退出当前账号吗？',
    confirmColor: '#2fe0a8',
    success: (res) => { if (res.confirm) logout() }
  })
}
</script>

<template>
  <view class="page-shell">
    <view class="nav">
      <text class="nav-title">　</text>
      <view class="nav-actions">
        <Icon name="search" :size="21" />
        <Icon name="more" :size="21" />
      </view>
    </view>

    <!-- 用户信息（真实登录态） -->
    <view class="profile card">
      <view class="row profile-top">
        <view class="big-avatar"><text class="big-avatar-text">{{ user ? 'AI' : '?' }}</text></view>
        <view class="profile-info">
          <text class="nickname">{{ nickname }}</text>
          <view class="row badges">
            <view class="badge pro"><Icon name="crown" :size="12" /><text>{{ tierLabel }}</text></view>
            <view class="badge lv"><text>ID {{ user ? user.userId : '--' }}</text></view>
          </view>
        </view>
        <view class="row profile-icons">
          <Icon name="card" :size="19" />
          <Icon name="settings" :size="19" />
        </view>
      </view>
      <view class="stat-row">
        <view class="stat"><text class="stat-num">128</text><text class="stat-label">作品</text></view>
        <view class="stat"><text class="stat-num">264</text><text class="stat-label">生成次数</text></view>
        <view class="stat"><text class="stat-num">36</text><text class="stat-label">收藏</text></view>
      </view>
    </view>

    <!-- 会员与额度：接入 /me/quota 真实剩余额度 -->
    <view class="quota card">
      <view class="between quota-head">
        <text class="quota-title">会员与额度</text>
        <Icon name="chevron" :size="17" />
      </view>
      <view class="between quota-line">
        <text class="quota-label">剩余额度 <text class="quota-strong">{{ quotaTotal === null ? '--' : quotaTotal }}</text> 次</text>
        <text class="quota-label">当前档位 <text class="quota-strong">{{ tierLabel }}</text></text>
      </view>
      <view class="progress"><view class="progress-fill" :style="{ width: progressWidth }" /></view>
      <view class="row quota-actions">
        <view class="btn-primary quota-btn" @tap="toast('补充额度')">补充额度</view>
        <view class="btn-ghost quota-btn" @tap="toast('查看权益')">查看权益</view>
      </view>
    </view>

    <!-- 菜单 -->
    <view class="menu card">
      <view v-for="(item, i) in menus" :key="item.label" class="menu-row" :class="{ 'no-line': i === menus.length - 1 }" @tap="open(item)">
        <view class="row menu-left"><Icon :name="item.icon" :size="19" /><text class="menu-label">{{ item.label }}</text></view>
        <Icon name="chevron" :size="16" />
      </view>
    </view>

    <!-- 账号操作 -->
    <view v-if="user" class="btn-ghost logout-btn" @tap="onLogout">退出登录</view>
    <view v-else class="btn-primary logout-btn" @tap="goLogin">登录 / 注册</view>

    <TabBar current="profile" />
  </view>
</template>

<style scoped>
.profile { padding: 18px 16px 16px; background: linear-gradient(135deg, rgba(34, 48, 78, .9), rgba(22, 30, 50, .9)); }
.profile-top { gap: 12px; }
.big-avatar {
  width: 56px; height: 56px; border-radius: 50%; flex-shrink: 0;
  background: linear-gradient(140deg, #7ee8ff, #5b8cff);
  display: flex; align-items: center; justify-content: center;
  border: 3px solid rgba(120, 220, 255, .35);
}
.big-avatar-text { font-size: 24px; font-weight: 700; color: #0b2340; }
.profile-info { display: flex; flex-direction: column; gap: 8px; flex: 1; }
.nickname { font-size: 18px; font-weight: 700; }
.badges { gap: 8px; }
.badge { display: flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 999px; font-size: 10px; }
.badge.pro { background: rgba(139, 108, 255, .25); color: #c4b0ff; border: 1px solid rgba(139, 108, 255, .45); }
.badge.lv { background: rgba(59, 140, 255, .2); color: #9dc6ff; border: 1px solid rgba(59, 140, 255, .4); }
.profile-icons { gap: 12px; }
.stat-row { display: flex; margin-top: 18px; padding-top: 14px; border-top: 1px solid rgba(255,255,255,.08); }
.stat { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px; }
.stat-num { font-size: 18px; font-weight: 700; }
.stat-label { font-size: 11px; color: #8b97ab; }

.quota { padding: 16px; margin-top: 14px; background: rgba(20, 27, 42, .78); }
.quota-title { font-size: 14px; font-weight: 600; }
.quota-line { margin-top: 16px; }
.quota-label { font-size: 12px; color: #9aa7ba; }
.quota-strong { font-size: 15px; font-weight: 700; color: #eef3f8; }
.progress { height: 7px; border-radius: 7px; background: rgba(255,255,255,.09); margin-top: 12px; overflow: hidden; }
.progress-fill { height: 100%; border-radius: 7px; background: linear-gradient(90deg, #4a6bff, #2fe0a8); }
.quota-actions { gap: 10px; margin-top: 16px; }
.quota-btn { flex: 1; height: 40px; line-height: 40px; }
.quota-btn.btn-ghost { flex: .7; }

.menu { margin-top: 14px; padding: 0 16px; background: rgba(20, 27, 42, .78); }
.menu-row {
  display: flex; align-items: center; justify-content: space-between;
  height: 52px; border-bottom: 1px solid rgba(255,255,255,.07);
}
.menu-row.no-line { border-bottom: none; }
.menu-left { gap: 12px; }
.menu-label { font-size: 13.5px; color: #dbe5f0; }
.logout-btn { margin-top: 18px; width: 100%; }
</style>
