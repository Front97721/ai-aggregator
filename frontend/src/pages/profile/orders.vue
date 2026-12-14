<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { listOrders } from '../../api/app'
import type { OrderItem } from '../../api/types'

const orders = ref<OrderItem[]>([])
const loading = ref(false)
onShow(load)

async function load() {
  loading.value = true
  try { orders.value = await listOrders() } catch { /* ignore */ } finally { loading.value = false }
}
function goBack() { uni.navigateBack() }
function goPayment() { uni.navigateTo({ url: '/pages/profile/payment' }) }
</script>

<template>
  <view class="page-shell sub-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">订单记录</text>
    </view>

    <view v-if="!orders.length && !loading" class="empty">
      <Icon name="order" :size="40" />
      <text class="muted">暂无订单，补充额度后这里会显示真实记录</text>
      <view class="btn-primary empty-btn" @tap="goPayment">去补充额度</view>
    </view>

    <view v-for="o in orders" :key="o.id" class="order card">
      <view class="between">
        <text class="order-title">{{ o.title }}</text>
        <text class="order-amount">¥{{ o.amount.toFixed(2) }}</text>
      </view>
      <view class="between order-meta">
        <text class="muted">订单号 {{ o.orderNo }}</text>
        <text class="status">{{ o.status === 'paid' ? '已完成' : o.status }}</text>
      </view>
      <view class="between order-meta">
        <text class="muted">{{ o.createdAt ? o.createdAt.replace('T', ' ').slice(0, 19) : '' }}</text>
        <text class="quota">+{{ o.quotaGranted }} 次</text>
      </view>
    </view>
  </view>
</template>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.empty { display: flex; flex-direction: column; align-items: center; gap: 14px; padding: 80px 0; text-align: center; }
.empty-btn { width: 160px; }
.order { padding: 16px; margin-bottom: 12px; background: rgba(20, 27, 42, .78); }
.order-title { font-size: 14px; font-weight: 600; }
.order-amount { font-size: 15px; font-weight: 700; color: #2fe0a8; }
.order-meta { margin-top: 10px; }
.status { font-size: 11px; color: #2fe0a8; }
.quota { font-size: 12px; color: #2fe0a8; font-weight: 600; }
</style>
