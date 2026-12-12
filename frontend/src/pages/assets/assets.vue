<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'

type AssetType = '图片' | '视频' | '文档'
interface Asset { id: number; type: AssetType; h: number; bg: string; star: boolean; saved?: boolean }

const tabs = ['全部', '图片', '视频', '收藏', '最近']
const tab = ref('全部')
const multi = ref(false)
const selected = ref<number[]>([])

const assets: Asset[] = [
  { id: 1, type: '图片', h: 168, bg: 'linear-gradient(160deg,#123a5c,#0d1b3a 60%,#1b2c5e)', star: false },
  { id: 2, type: '图片', h: 210, bg: 'linear-gradient(160deg,#1b2740,#0a1226 65%,#2a3c6b)', star: true },
  { id: 3, type: '视频', h: 168, bg: 'linear-gradient(160deg,#243a4a,#0b1a22 65%,#38566b)', star: true, saved: true },
  { id: 4, type: '文档', h: 210, bg: 'linear-gradient(160deg,#101c2e,#08121f 70%,#1d3350)', star: false, saved: true },
  { id: 5, type: '图片', h: 180, bg: 'linear-gradient(160deg,#3a3550,#151229 65%,#4b3d6b)', star: false },
  { id: 6, type: '文档', h: 150, bg: 'linear-gradient(160deg,#1a2b3c,#0d1622 70%,#2c4a63)', star: true }
]

const shown = computed(() => {
  if (tab.value === '收藏') return assets.filter(a => a.star || a.saved)
  if (tab.value === '最近') return assets.slice(0, 4)
  if (tab.value === '全部') return assets
  return assets.filter(a => a.type === tab.value)
})

function toggle(id: number) {
  const i = selected.value.indexOf(id)
  if (i >= 0) selected.value.splice(i, 1)
  else selected.value.push(id)
}
function tapAsset(a: Asset) {
  if (multi.value) { toggle(a.id); return }
  a.star = !a.star
}
function onAction(name: string) {
  if (name === '多选') { multi.value = !multi.value; selected.value = []; return }
  uni.showToast({ title: `${name}（框架占位）`, icon: 'none' })
}
</script>

<template>
  <view class="page-shell">
    <view class="nav">
      <text class="nav-title">素材与作品</text>
      <Icon name="filter" :size="21" />
    </view>

    <!-- 分类 -->
    <view class="tabs">
      <view v-for="t in tabs" :key="t" class="tab" @tap="tab = t">
        <text class="tab-text" :class="{ on: tab === t }">{{ t }}</text>
        <view v-if="tab === t" class="underline" />
      </view>
    </view>

    <!-- 统计 -->
    <view class="stats card">
      <view class="stat"><text class="stat-label">我的作品</text><text class="stat-num">128</text></view>
      <view class="stat"><text class="stat-label">收藏</text><text class="stat-num">36</text></view>
      <view class="stat"><text class="stat-label">最近生成</text><text class="stat-num">24</text></view>
      <view class="sort-btn" @tap="onAction('整理文件夹')"><text>整理文件夹</text></view>
    </view>

    <!-- 双列作品流 -->
    <view class="masonry">
      <view class="column">
        <view v-for="a in shown.filter((_, i) => i % 2 === 0)" :key="a.id" class="asset" :style="{ height: a.h + 'px', background: a.bg }" @tap="tapAsset(a)">
          <view class="asset-glow" />
          <view class="asset-foot">
            <view class="type-tag"><Icon :name="a.type === '文档' ? 'file' : a.type === '视频' ? 'videoplay' : 'image'" :size="12" /><text>{{ a.type }}</text></view>
            <view class="star-box" :class="{ checked: selected.includes(a.id) }"><Icon name="star" :size="14" :active="a.star" /></view>
          </view>
          <text v-if="a.saved" class="saved">已收藏</text>
        </view>
      </view>
      <view class="column">
        <view v-for="a in shown.filter((_, i) => i % 2 === 1)" :key="a.id" class="asset" :style="{ height: a.h + 'px', background: a.bg }" @tap="tapAsset(a)">
          <view class="asset-glow" />
          <view class="asset-foot">
            <view class="type-tag"><Icon :name="a.type === '文档' ? 'file' : a.type === '视频' ? 'videoplay' : 'image'" :size="12" /><text>{{ a.type }}</text></view>
            <view class="star-box" :class="{ checked: selected.includes(a.id) }"><Icon name="star" :size="14" :active="a.star" /></view>
          </view>
          <text v-if="a.saved" class="saved">已收藏</text>
        </view>
      </view>
    </view>

    <!-- 浮动操作条 -->
    <view class="action-bar">
      <view class="action" @tap="onAction('多选')"><Icon name="check" :size="17" :active="multi" /><text>多选</text></view>
      <view class="action" @tap="onAction('上传')"><Icon name="upload" :size="17" /><text>上传</text></view>
      <view class="action primary-action" @tap="onAction('新建文件夹')"><Icon name="folderplus" :size="17" /><text>新建文件夹</text></view>
    </view>

    <TabBar current="assets" />
  </view>
</template>

<style scoped>
.tabs { display: flex; gap: 24px; margin-bottom: 16px; }
.tab { position: relative; padding-bottom: 10px; }
.tab-text { font-size: 14px; color: #8b97ab; }
.tab-text.on { color: #2fe0a8; font-weight: 700; }
.underline { position: absolute; bottom: 0; left: 0; width: 22px; height: 3px; border-radius: 3px; background: #2fe0a8; }
.stats { display: flex; align-items: center; gap: 20px; padding: 14px; background: rgba(20, 27, 42, .78); }
.stat { display: flex; flex-direction: column; gap: 5px; }
.stat-label { font-size: 11px; color: #8b97ab; }
.stat-num { font-size: 18px; font-weight: 700; }
.sort-btn {
  margin-left: auto; padding: 8px 12px; border-radius: 999px;
  background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b;
  font-size: 11px; font-weight: 700;
}
.masonry { display: flex; gap: 10px; margin-top: 14px; }
.column { flex: 1; display: flex; flex-direction: column; gap: 10px; }
.asset { position: relative; overflow: hidden; border-radius: 14px; border: 1px solid rgba(255,255,255,.07); }
.asset-glow {
  position: absolute; right: -20px; top: 12%; width: 120px; height: 120px; border-radius: 50%;
  background: radial-gradient(circle, rgba(90, 190, 255, .28), transparent 70%);
}
.asset-foot {
  position: absolute; left: 8px; right: 8px; bottom: 8px;
  display: flex; align-items: center; justify-content: space-between;
}
.type-tag {
  display: flex; align-items: center; gap: 3px; padding: 3px 7px; border-radius: 6px;
  background: rgba(10, 20, 35, .72); font-size: 10px; color: #c8d6e6;
}
.star-box { padding: 3px; border-radius: 6px; background: rgba(10, 20, 35, .55); }
.star-box.checked { background: rgba(47, 224, 168, .3); }
.saved { position: absolute; right: 8px; top: 8px; font-size: 10px; color: #2fe0a8; background: rgba(8, 24, 22, .7); padding: 3px 7px; border-radius: 6px; }
.action-bar {
  position: fixed; left: 20px; right: 20px; bottom: 76px; z-index: 90;
  display: flex; align-items: center; gap: 8px; padding: 10px;
  background: rgba(28, 37, 56, .94); border: 1px solid rgba(255,255,255,.09);
  border-radius: 999px; box-shadow: 0 8px 28px rgba(0,0,0,.4);
}
.action { display: flex; align-items: center; gap: 5px; font-size: 12px; color: #c6d2e0; padding: 6px 10px; border-radius: 999px; }
.primary-action { margin-left: auto; background: rgba(255,255,255,.08); }
</style>
