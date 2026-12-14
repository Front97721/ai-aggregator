<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import {
  getUnreadNotificationCount, listNotifications, markAllNotificationsRead, markNotificationRead,
} from '../../api/app'
import type { NotificationItem } from '../../api/types'

const items = ref<NotificationItem[]>([])
const unreadCount = ref(0)
const loading = ref(false)
const filter = ref<'all' | 'unread'>('all')
const expandedId = ref<number | null>(null)

const summary = computed(() => (unreadCount.value > 0 ? `未读 ${unreadCount.value} 条` : '全部消息已读'))

onShow(() => {
  load()
  refreshUnread()
})

async function load() {
  loading.value = true
  try {
    const data = await listNotifications({ page: 1, pageSize: 50, unread: filter.value === 'unread' })
    items.value = data.items
    unreadCount.value = data.unreadCount
  } catch { /* 错误提示由请求层统一处理 */ } finally {
    loading.value = false
  }
}

async function refreshUnread() {
  try {
    const res = await getUnreadNotificationCount()
    unreadCount.value = res.unreadCount
  } catch { /* ignore */ }
}

function switchFilter(next: 'all' | 'unread') {
  if (filter.value === next) return
  filter.value = next
  expandedId.value = null
  load()
}

/** 点击卡片：展开/收起详情，未读时同步标记已读并递减未读数。 */
async function toggle(item: NotificationItem) {
  expandedId.value = expandedId.value === item.id ? null : item.id
  if (!item.isRead) {
    item.isRead = true
    unreadCount.value = Math.max(0, unreadCount.value - 1)
    try {
      await markNotificationRead(item.id)
    } catch {
      item.isRead = false
      refreshUnread()
    }
  }
}

async function readAll() {
  if (unreadCount.value === 0) return
  try {
    await markAllNotificationsRead()
    items.value.forEach((i) => { i.isRead = true })
    unreadCount.value = 0
    uni.showToast({ title: '已全部标记为已读', icon: 'none' })
    if (filter.value === 'unread') items.value = []
  } catch { /* ignore */ }
}

function openLink(item: NotificationItem) {
  const link = item.link
  if (!link) return
  uni.navigateTo({ url: link })
}

function goBack() { uni.navigateBack() }

function iconOf(item: NotificationItem): string {
  if (item.category === 'quota') return 'diamond'
  if (item.category === 'task') return 'sparkle'
  return 'bell'
}

function formatTime(value: string | null): string {
  if (!value) return ''
  const iso = value.replace('T', ' ')
  const now = new Date()
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
  return iso.slice(0, 10) === today ? iso.slice(11, 16) : iso.slice(5, 16)
}
</script>

<template>
  <view class="page-shell message-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">消息中心</text>
      <text class="read-all" :class="{ disabled: unreadCount === 0 }" @tap="readAll">全部已读</text>
    </view>

    <view class="summary">
      <text class="summary-text">{{ summary }}</text>
      <view class="filter-row">
        <text class="chip" :class="{ active: filter === 'all' }" @tap="switchFilter('all')">全部</text>
        <text class="chip" :class="{ active: filter === 'unread' }" @tap="switchFilter('unread')">未读</text>
      </view>
    </view>

    <view v-if="!items.length && !loading" class="empty">
      <Icon name="bell" :size="40" />
      <text class="muted">暂无消息，生成任务完成或额度变动后会在这里通知你</text>
    </view>

    <view
      v-for="item in items" :key="item.id"
      class="notif card" :class="{ unread: !item.isRead, expanded: expandedId === item.id }"
      @tap="toggle(item)"
    >
      <view class="notif-head">
        <view class="notif-icon"><Icon :name="iconOf(item)" :size="18" /></view>
        <view class="notif-title-wrap">
          <view class="notif-title-row">
            <text class="notif-title">{{ item.title }}</text>
            <view v-if="!item.isRead" class="unread-dot" />
          </view>
          <text class="notif-time">{{ formatTime(item.createdAt) }}</text>
        </view>
      </view>
      <text class="notif-content">{{ item.content }}</text>
      <view v-if="expandedId === item.id" class="notif-foot">
        <text class="muted">{{ item.isRead ? '已读' : '未读' }}</text>
        <text v-if="item.link" class="notif-link" @tap.stop="openLink(item)">查看详情 ›</text>
      </view>
    </view>
  </view>
</template>

<style scoped>
.message-page { padding-top: 4px; }
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; flex: 1; }
.read-all { font-size: 13px; color: var(--accent); }
.read-all.disabled { color: #5c6879; }

.summary { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.summary-text { font-size: 12px; color: var(--muted); }
.filter-row { display: flex; gap: 8px; }

.empty { display: flex; flex-direction: column; align-items: center; gap: 14px; padding: 80px 24px; text-align: center; }

.notif { position: relative; padding: 14px 16px; margin-bottom: 12px; background: rgba(20, 27, 42, .78); overflow: hidden; }
.notif.unread::before {
  content: ''; position: absolute; left: 0; top: 14px; bottom: 14px; width: 3px;
  border-radius: 3px; background: linear-gradient(180deg, #36e6b0, #2ecbc0);
}
.notif-head { display: flex; align-items: flex-start; gap: 10px; }
.notif-icon {
  width: 32px; height: 32px; border-radius: 10px; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(140deg, rgba(47, 224, 168, .14), rgba(59, 140, 255, .1));
  border: 1px solid rgba(120, 170, 210, .22);
}
.notif-title-wrap { flex: 1; min-width: 0; }
.notif-title-row { display: flex; align-items: center; gap: 6px; }
.notif-title { font-size: 14px; font-weight: 600; }
.unread-dot { width: 7px; height: 7px; border-radius: 50%; background: #ff4d5e; flex-shrink: 0; }
.notif-time { display: block; margin-top: 3px; font-size: 11px; color: #6f7c90; }
.notif-content {
  display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden;
  margin-top: 10px; font-size: 12.5px; line-height: 1.6; color: #a8b5c8;
}
.notif.expanded .notif-content { display: block; -webkit-line-clamp: unset; }
.notif-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 10px; padding-top: 10px; border-top: 1px solid rgba(255, 255, 255, .06); }
.notif-link { font-size: 12.5px; color: var(--accent); font-weight: 600; }
</style>
