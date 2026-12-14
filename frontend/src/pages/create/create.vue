<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'
import { getUnreadNotificationCount } from '../../api/app'
import { FEATURED_PAGES, COMMON_TOOLS, openCapability } from '../../data/capabilities'
import type { CapabilityItem } from '../../data/capabilities'

const featurePage = ref(0)
const unreadCount = ref(0)

onShow(refreshUnread)

async function refreshUnread() {
  try {
    const res = await getUnreadNotificationCount()
    unreadCount.value = res.unreadCount
  } catch { /* 未登录或网络异常时保持静默，红点不显示 */ }
}

function goMessages() { uni.navigateTo({ url: '/pages/message/message' }) }

function open(item: CapabilityItem) { openCapability(item) }
function onFeatureChange(e: { detail: { current: number } }) {
  featurePage.value = e.detail.current
}
</script>

<template>
  <view class="page-shell create-page">
    <!-- 顶部导航 -->
    <view class="nav">
      <text class="nav-title">AI 聚合工坊</text>
      <view class="nav-actions">
        <view class="bell-wrap" @tap="goMessages">
          <Icon name="bell" :size="21" />
          <view v-if="unreadCount > 0" class="bell-badge">
            <text class="bell-badge-text">{{ unreadCount > 99 ? '99+' : unreadCount }}</text>
          </view>
        </view>
        <view class="avatar"><text class="avatar-text">A</text></view>
      </view>
    </view>

    <!-- 引导卡 -->
    <view class="hero card">
      <view class="hero-copy">
        <text class="hero-title">今天想创作什么？</text>
        <text class="hero-sub">选择一个 AI 能力，快速开始你的创作</text>
      </view>
      <view class="hero-art"><text class="hero-ai">AI</text></view>
    </view>

    <!-- 四宫格主能力：左右滑动切换 -->
    <view class="featured-wrap">
      <swiper class="featured-swiper" :current="featurePage" circular @change="onFeatureChange">
        <swiper-item v-for="(page, pi) in FEATURED_PAGES" :key="pi">
          <view class="featured">
            <view
              v-for="item in page"
              :key="item.id"
              class="feature card"
              :class="'theme-' + item.theme"
              @tap="open(item)"
            >
              <view class="feature-flower" :class="'flower-' + item.theme" />
              <text class="feature-name">{{ item.name }}</text>
              <view class="feature-foot">
                <Icon :name="item.icon" :size="18" />
                <text class="feature-desc">{{ item.desc }}</text>
              </view>
            </view>
          </view>
        </swiper-item>
      </swiper>
      <view class="page-dots">
        <view
          v-for="(page, pi) in FEATURED_PAGES"
          :key="pi"
          class="page-dot"
          :class="{ active: featurePage === pi }"
          @tap="featurePage = pi"
        />
      </view>
    </view>

    <!-- 常用工具 -->
    <view class="section-title">常用工具</view>
    <view class="tools-panel card">
      <view
        v-for="item in COMMON_TOOLS"
        :key="item.id"
        class="tool-cell"
        @tap="open(item)"
      >
        <view class="tool-icon"><Icon :name="item.icon" :size="21" /></view>
        <text class="tool-name">{{ item.name }}</text>
      </view>
    </view>

    <TabBar current="create" />
  </view>
</template>

<style scoped>
.create-page { padding-top: 4px; }
.bell-wrap { position: relative; display: flex; align-items: center; justify-content: center; }
.bell-badge {
  position: absolute; top: -5px; right: -9px;
  min-width: 15px; height: 15px; padding: 0 4px; box-sizing: border-box;
  border-radius: 999px; background: #ff4d5e;
  display: flex; align-items: center; justify-content: center;
  border: 1.5px solid #0b0f1a;
}
.bell-badge-text { font-size: 9px; font-weight: 700; color: #fff; line-height: 1; }
.avatar {
  width: 32px; height: 32px; border-radius: 50%;
  background: linear-gradient(140deg, #5b8cff, #9a6cff);
  display: flex; align-items: center; justify-content: center;
  border: 1.5px solid rgba(255, 255, 255, .35);
}
.avatar-text { font-size: 14px; font-weight: 700; color: #fff; }

.hero {
  position: relative; overflow: hidden; min-height: 108px;
  padding: 20px; display: flex; align-items: center;
  background: linear-gradient(105deg, rgba(30, 44, 66, .92), rgba(24, 33, 55, .8));
}
.hero-copy { display: flex; flex-direction: column; gap: 8px; z-index: 2; }
.hero-title { font-size: 20px; font-weight: 700; }
.hero-sub { font-size: 12px; color: #a8b5c8; }
.hero-art {
  position: absolute; right: 8px; top: -14px; width: 128px; height: 128px;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #7ee8ff, #2b7bff 45%, #1240a8 75%);
  box-shadow: 0 10px 34px rgba(43, 123, 255, .55), inset -8px -10px 22px rgba(6, 20, 70, .5);
  display: flex; align-items: center; justify-content: center;
  transform: rotate(-12deg);
}
.hero-ai { font-size: 50px; font-weight: 800; color: rgba(255, 255, 255, .94); font-style: italic; letter-spacing: -4px; }

.featured-wrap { margin-top: 14px; }
.featured-swiper { height: 292px; }
.featured { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; height: 292px; }
.page-dots { display: flex; justify-content: center; gap: 6px; padding-top: 10px; }
.page-dot { width: 6px; height: 6px; border-radius: 6px; background: rgba(255, 255, 255, .22); transition: all .2s; }
.page-dot.active { width: 18px; background: #2fe0a8; }
.feature {
  position: relative; overflow: hidden; height: 140px; padding: 14px;
  display: flex; flex-direction: column; justify-content: space-between;
}
.theme-teal { background: linear-gradient(150deg, rgba(18, 58, 52, .72), rgba(15, 27, 40, .9)); border-color: rgba(47, 224, 168, .55); }
.theme-purple { background: linear-gradient(150deg, rgba(52, 33, 66, .72), rgba(24, 20, 38, .9)); border-color: rgba(139, 108, 255, .5); }
.theme-blue { background: linear-gradient(150deg, rgba(20, 42, 78, .8), rgba(14, 24, 44, .92)); border-color: rgba(59, 140, 255, .6); }
.theme-indigo { background: linear-gradient(150deg, rgba(42, 30, 76, .78), rgba(20, 20, 40, .92)); border-color: rgba(122, 96, 240, .55); }
.feature-flower {
  position: absolute; right: -14px; top: 18px; width: 96px; height: 96px;
  border-radius: 46% 54% 60% 40% / 55% 42% 58% 45%;
  filter: blur(.4px); opacity: .92; transform: rotate(22deg);
  box-shadow: inset -10px -12px 24px rgba(0, 0, 0, .35), 0 8px 24px rgba(0, 0, 0, .25);
}
.flower-teal { background: radial-gradient(circle at 35% 30%, #8ffbe0, #25b9a4 48%, #0c5f66 85%); }
.flower-purple { background: radial-gradient(circle at 35% 30%, #d9c4ff, #8b6cff 48%, #45309c 85%); }
.flower-blue { background: radial-gradient(circle at 35% 30%, #a9d8ff, #3b8cff 48%, #17439c 85%); }
.flower-indigo { background: radial-gradient(circle at 35% 30%, #c6b4ff, #7960e8 48%, #3a2a8c 85%); }
.feature-name { font-size: 17px; font-weight: 700; z-index: 2; }
.feature-foot { display: flex; flex-direction: column; gap: 5px; z-index: 2; }
.feature-desc { font-size: 11px; color: #a8b5c8; }

.tools-panel {
  display: grid; grid-template-columns: repeat(5, 1fr);
  gap: 14px 4px; padding: 16px 10px;
  background: rgba(20, 27, 42, .78);
}
.tool-cell { display: flex; flex-direction: column; align-items: center; gap: 7px; }
.tool-icon {
  width: 42px; height: 42px; border-radius: 13px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(140deg, rgba(47, 224, 168, .13), rgba(59, 140, 255, .10));
  border: 1px solid rgba(120, 170, 210, .22);
}
.tool-name { font-size: 10.5px; color: #b8c4d4; text-align: center; white-space: nowrap; }
</style>
