<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'
import { GROUPS, CATEGORY_TABS, CAPABILITIES, openCapability } from '../../data/capabilities'
import type { CapabilityItem, GroupKey } from '../../data/capabilities'

const category = ref<GroupKey | 'all'>('all')
const keyword = ref('')

const groups = computed(() =>
  GROUPS
    .filter(g => category.value === 'all' || g.key === category.value)
    .map(g => ({
      ...g,
      items: CAPABILITIES.filter(
        c => c.group === g.key &&
          (category.value === 'all' || c.group === category.value) &&
          (!keyword.value || c.name.includes(keyword.value) || c.desc.includes(keyword.value))
      )
    }))
    .filter(g => g.items.length > 0)
)

function open(item: CapabilityItem) { openCapability(item) }
</script>

<template>
  <view class="page-shell">
    <view class="nav"><text class="nav-title">AI 工具</text></view>

    <!-- 搜索 -->
    <view class="search-bar">
      <Icon name="search" :size="18" />
      <input
        class="search-input"
        v-model="keyword"
        placeholder="搜索工具，如：抠图、配音、脚本生成"
        placeholder-style="color:#6f7c90"
      />
    </view>

    <!-- 分类 -->
    <view class="tabs">
      <view
        v-for="tab in CATEGORY_TABS"
        :key="tab.key"
        class="tab"
        :class="{ 'tab-active': category === tab.key }"
        @tap="category = tab.key"
      >
        <text class="tab-text">{{ tab.label }}</text>
        <view v-if="category === tab.key" class="tab-underline" />
      </view>
    </view>

    <!-- 分组工具 -->
    <view v-for="g in groups" :key="g.key" class="group card">
      <text class="group-title">{{ g.label }}</text>
      <view class="grid">
        <view v-for="item in g.items" :key="item.id" class="cell" @tap="open(item)">
          <view class="cell-icon"><Icon :name="item.icon" :size="23" /></view>
          <text class="cell-name">{{ item.name }}</text>
        </view>
      </view>
    </view>

    <view v-if="groups.length === 0" class="empty muted">没有匹配的工具，换个关键词试试</view>

    <TabBar current="tools" />
  </view>
</template>

<style scoped>
.search-input { flex: 1; font-size: 13px; height: 40px; }
.tabs { display: flex; align-items: center; gap: 22px; margin: 18px 0 4px; }
.tab { position: relative; padding-bottom: 10px; }
.tab-text { font-size: 15px; color: #8b97ab; }
.tab-active .tab-text { color: #eef3f8; font-weight: 700; }
.tab-underline {
  position: absolute; bottom: 0; left: 50%; transform: translateX(-50%);
  width: 20px; height: 3px; border-radius: 3px; background: #2fe0a8;
}
.group { padding: 16px 14px 18px; margin-top: 16px; background: rgba(20, 27, 42, .72); }
.group-title { font-size: 15px; font-weight: 600; display: block; margin-bottom: 14px; }
.grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px 8px; }
.cell { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.cell-icon {
  width: 100%; height: 58px; border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(150deg, rgba(47, 224, 168, .07), rgba(59, 140, 255, .07));
  border: 1px solid rgba(120, 170, 210, .22);
}
.cell-name { font-size: 11px; color: #c2cddc; text-align: center; white-space: nowrap; }
.empty { text-align: center; padding: 60px 0; }
</style>
