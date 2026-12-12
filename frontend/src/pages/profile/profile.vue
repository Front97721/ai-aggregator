<script setup lang="ts">
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'

interface MenuItem { label: string; icon: string; route?: string }
const menus: MenuItem[] = [
  { label: '订单记录', icon: 'order' },
  { label: '支付管理', icon: 'card' },
  { label: '提示词收藏', icon: 'star' },
  { label: '模型偏好', icon: 'sparkle', route: '/pages/task/task?capability=image.text2img' },
  { label: '帮助与反馈', icon: 'shield' },
  { label: '账号安全', icon: 'settings' }
]

function open(item: MenuItem) {
  if (item.route) { uni.navigateTo({ url: item.route }); return }
  toast(`${item.label}（框架占位）`)
}
function toast(title: string) {
  uni.showToast({ title, icon: 'none' })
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

    <!-- 用户信息 -->
    <view class="profile card">
      <view class="row profile-top">
        <view class="big-avatar"><text class="big-avatar-text">A</text></view>
        <view class="profile-info">
          <text class="nickname">创作者 Alpha</text>
          <view class="row badges">
            <view class="badge pro"><Icon name="crown" :size="12" /><text>Pro 会员</text></view>
            <view class="badge lv"><text>Lv.4</text></view>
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

    <!-- 会员与额度 -->
    <view class="quota card">
      <view class="between quota-head">
        <text class="quota-title">会员与额度</text>
        <Icon name="chevron" :size="17" />
      </view>
      <view class="between quota-line">
        <text class="quota-label">今日剩余额度 <text class="quota-strong">18</text> 次</text>
        <text class="quota-label">本月已用额度 <text class="quota-strong">42</text> 次</text>
      </view>
      <view class="progress"><view class="progress-fill" /></view>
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
.progress-fill { width: 66%; height: 100%; border-radius: 7px; background: linear-gradient(90deg, #4a6bff, #2fe0a8); }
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
</style>
