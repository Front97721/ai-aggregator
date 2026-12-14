<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { createOrder, getMyStats, listOrders, listQuotaPacks } from '../../api/app'
import type { OrderItem, QuotaPack, UserStats } from '../../api/types'

const packs = ref<QuotaPack[]>([])
const stats = ref<UserStats | null>(null)
const recent = ref<OrderItem[]>([])
const buying = ref('')
onShow(load)

async function load() {
  try { packs.value = await listQuotaPacks() } catch { /* ignore */ }
  try { stats.value = await getMyStats() } catch { /* ignore */ }
  try { recent.value = (await listOrders()).slice(0, 3) } catch { /* ignore */ }
}
function goBack() { uni.navigateBack() }
function goOrders() { uni.navigateTo({ url: '/pages/profile/orders' }) }

function buy(p: QuotaPack) {
  uni.showModal({
    title: '确认购买',
    content: `将补充 ${p.quota} 次额度，金额 ¥${p.price.toFixed(2)}。本地环境为额度包直发，创建后立即到账。`,
    confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      buying.value = p.id
      try {
        await createOrder(p.id)
        uni.showToast({ icon: 'none', title: '额度已到账' })
        await load()
      } catch {
        uni.showToast({ icon: 'none', title: '购买失败' })
      } finally { buying.value = '' }
    }
  })
}
</script>

<template>
  <view class="page-shell sub-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">支付管理</text>
    </view>

    <view class="balance card">
      <text class="balance-label">当前剩余额度</text>
      <text class="balance-num">{{ stats?.quotaTotal ?? '--' }} <text class="balance-unit">次</text></text>
      <text class="balance-sub">已生成 {{ stats?.generations ?? 0 }} 次 · 作品 {{ stats?.works ?? 0 }} 个</text>
    </view>

    <text class="section-title">额度包</text>
    <view v-for="p in packs" :key="p.id" class="pack card">
      <view class="pack-info">
        <text class="pack-name">{{ p.name }}</text>
        <text class="pack-desc">按能力均分到账，全部真实模型可用</text>
      </view>
      <view class="pack-right">
        <text class="pack-price">¥{{ p.price.toFixed(2) }}</text>
        <view class="pack-btn" :class="{ disabled: buying === p.id }" @tap="buy(p)">{{ buying === p.id ? '处理中' : '购买' }}</view>
      </view>
    </view>

    <view v-if="recent.length" class="recent">
      <view class="between recent-head">
        <text class="section-title">最近订单</text>
        <text class="link" @tap="goOrders">全部</text>
      </view>
      <view v-for="o in recent" :key="o.id" class="recent-row card">
        <view>
          <text class="recent-title">{{ o.title }}</text>
          <text class="recent-time">{{ o.createdAt ? o.createdAt.replace('T', ' ').slice(0, 16) : '' }}</text>
        </view>
        <text class="recent-amount">¥{{ o.amount.toFixed(2) }}</text>
      </view>
    </view>

    <text class="tip">说明：本地环境未接入支付网关，购买即创建真实订单并把额度写入 MySQL；生产环境替换为收银台回调后发放。</text>
  </view>
</template>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.balance { padding: 20px; background: linear-gradient(135deg, rgba(34, 60, 80, .9), rgba(22, 30, 50, .9)); display: flex; flex-direction: column; gap: 8px; }
.balance-label { font-size: 12px; color: #9aa7ba; }
.balance-num { font-size: 30px; font-weight: 700; color: #2fe0a8; }
.balance-unit { font-size: 13px; color: #9aa7ba; font-weight: 400; }
.balance-sub { font-size: 11px; color: #8b97ab; }
.pack { display: flex; align-items: center; justify-content: space-between; padding: 16px; margin-bottom: 12px; background: rgba(20, 27, 42, .78); }
.pack-info { display: flex; flex-direction: column; gap: 6px; }
.pack-name { font-size: 14px; font-weight: 600; }
.pack-desc { font-size: 11px; color: #8b97ab; }
.pack-right { display: flex; flex-direction: column; align-items: flex-end; gap: 8px; }
.pack-price { font-size: 15px; font-weight: 700; color: #eef3f8; }
.pack-btn { padding: 6px 16px; border-radius: 999px; background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b; font-size: 12px; font-weight: 700; }
.pack-btn.disabled { opacity: .6; }
.recent { margin-top: 8px; }
.recent-head { margin-bottom: 4px; }
.link { font-size: 12px; color: #2fe0a8; }
.recent-row { display: flex; align-items: center; justify-content: space-between; padding: 12px 14px; margin-bottom: 10px; }
.recent-title { font-size: 12.5px; color: #dbe5f0; display: block; }
.recent-time { font-size: 10px; color: #8b97ab; }
.recent-amount { font-size: 13px; color: #2fe0a8; font-weight: 600; }
.tip { display: block; margin-top: 18px; font-size: 11px; color: #6f7c90; line-height: 1.6; }
</style>
