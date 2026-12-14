<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onReachBottom, onShow } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import TabBar from '../../components/TabBar.vue'
import {
  createAsset, createFolder, deleteAssets, deleteFolder, listAssets, listFolders,
  moveAssets, updateAsset, uploadFile
} from '../../api/app'
import type { AssetItem, AssetStats, AssetType, FolderItem } from '../../api/types'

const tabs = ['全部', '图片', '视频', '收藏', '最近'] as const
const tab = ref<typeof tabs[number]>('全部')
const items = ref<AssetItem[]>([])
const stats = ref<AssetStats>({ works: 0, favorites: 0, recent: 0 })
const folders = ref<FolderItem[]>([])
const folderId = ref<number | null>(null)
const multi = ref(false)
const selected = ref<number[]>([])
const loading = ref(false)
const loadingMore = ref(false)
const page = ref(1)
const hasMore = ref(true)
const PAGE_SIZE = 10
const showFolders = ref(false)
const showNewFolder = ref(false)
const folderName = ref('')
const heights = [180, 210, 168, 196, 224, 172]

const shown = computed(() => items.value)

onShow(() => { load() })
onReachBottom(() => { loadMore() })

// H5 下页面滚动为 window，补充 window 滚动监听，确保触底一定能触发分页
onMounted(() => {
  if (typeof window !== 'undefined') {
    window.addEventListener('scroll', onWindowScroll, { passive: true })
  }
})
onUnmounted(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('scroll', onWindowScroll)
  }
})

function onWindowScroll() {
  const doc = document.documentElement
  if (window.innerHeight + window.scrollY >= doc.scrollHeight - 120) {
    loadMore()
  }
}

async function load(reset = true) {
  if (reset) {
    page.value = 1
    hasMore.value = true
    items.value = []
    selected.value = []
  }
  loading.value = reset
  try {
    const params: Record<string, string | number | boolean> = {
      page: page.value, pageSize: PAGE_SIZE
    }
    if (tab.value === '图片') params.type = 'image'
    if (tab.value === '视频') params.type = 'video'
    if (tab.value === '收藏') params.favorite = true
    if (tab.value === '最近') params.recent = true
    if (folderId.value !== null) params.folderId = folderId.value
    const res = await listAssets(params)
    items.value = reset ? res.items : items.value.concat(res.items)
    stats.value = res.stats
    hasMore.value = res.hasMore
    page.value = res.page
    if (reset) folders.value = await listFolders()
  } catch { /* 登录态由 request 统一处理 */ } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (!hasMore.value || loading.value || loadingMore.value) return
  loadingMore.value = true
  page.value += 1
  try {
    await load(false)
  } finally {
    loadingMore.value = false
  }
}

function switchTab(t: typeof tabs[number]) {
  tab.value = t
  folderId.value = null
  multi.value = false
  selected.value = []
  load()
}

function assetHeight(id: number) { return heights[id % heights.length] + 'px' }

function assetIcon(a: AssetItem) {
  return a.type === 'image' ? 'image' : a.type === 'video' ? 'videoplay' : a.type === 'audio' ? 'mic' : 'file'
}

function tapAsset(a: AssetItem) {
  if (multi.value) {
    const i = selected.value.indexOf(a.id)
    if (i >= 0) selected.value.splice(i, 1)
    else selected.value.push(a.id)
    return
  }
  if (a.type === 'image') {
    uni.previewImage({ urls: [a.url], current: a.url })
    return
  }
  if (a.type === 'video') {
    if (typeof (uni as any).previewMedia === 'function') {
      (uni as any).previewMedia({ sources: [{ url: a.url, type: 'video' }] })
      return
    }
    // #ifdef H5
    window.open(a.url, '_blank')
    // #endif
    return
  }
  if (a.type === 'audio') {
    const ctx = uni.createInnerAudioContext()
    ctx.src = a.url
    ctx.play()
    ctx.onEnded(() => ctx.destroy())
    return
  }
  uni.showToast({ icon: 'none', title: a.title || '文档素材' })
}

async function toggleFavorite(a: AssetItem) {
  try {
    const updated = await updateAsset(a.id, { favorite: !a.favorite })
    a.favorite = updated.favorite
    stats.value.favorites += updated.favorite ? 1 : -1
  } catch { uni.showToast({ icon: 'none', title: '操作失败' }) }
}

function toggleMulti() {
  multi.value = !multi.value
  selected.value = []
}

function upload() {
  uni.showActionSheet({
    itemList: ['上传图片', '上传音频 / 视频 / 文档'],
    success: (res) => {
      if (res.tapIndex === 0) {
        uni.chooseImage({
          count: 1,
          success: (r) => doUpload(r.tempFilePaths[0], 'image')
        })
      } else {
        const choose = (uni as any).chooseFile
        if (typeof choose !== 'function') {
          uni.showToast({ icon: 'none', title: '请使用 H5 端上传文件' })
          return
        }
        choose.call(uni, {
          count: 1,
          extension: ['.mp3', '.wav', '.m4a', '.mp4', '.mov', '.pdf', '.doc', '.docx', '.txt'],
          success: (r: { tempFilePaths: string[] }) => {
            const path = r.tempFilePaths[0]
            const ext = (path.split('?')[0].split('.').pop() || '').toLowerCase()
            const type: AssetType = ['mp3', 'wav', 'm4a', 'aac'].includes(ext) ? 'audio'
              : ['mp4', 'mov', 'webm'].includes(ext) ? 'video'
                : ['png', 'jpg', 'jpeg', 'webp', 'gif'].includes(ext) ? 'image' : 'document'
            doUpload(path, type)
          }
        })
      }
    }
  })
}

async function doUpload(path: string, type: AssetType) {
  uni.showLoading({ title: '上传中…' })
  try {
    const up = await uploadFile(path)
    await createAsset({ url: up.url, type, title: path.split('/').pop() || '上传素材', folderId: folderId.value })
    uni.showToast({ icon: 'none', title: '上传成功' })
    await load()
  } catch {
    uni.showToast({ icon: 'none', title: '上传失败' })
  } finally { uni.hideLoading() }
}

function newFolder() {
  folderName.value = ''
  showNewFolder.value = true
}
async function confirmNewFolder() {
  const name = folderName.value.trim()
  if (!name) { uni.showToast({ icon: 'none', title: '请输入文件夹名' }); return }
  try {
    await createFolder(name)
    showNewFolder.value = false
    await load()
    uni.showToast({ icon: 'none', title: '已创建' })
  } catch { uni.showToast({ icon: 'none', title: '创建失败或重名' }) }
}

function pickFolder(f: FolderItem | null) {
  folderId.value = f ? f.id : null
  showFolders.value = false
  load()
}

function removeFolder(f: FolderItem) {
  uni.showModal({
    title: '删除文件夹', content: '文件夹内素材会回到未分组，确定删除？', confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      try { await deleteFolder(f.id); if (folderId.value === f.id) folderId.value = null; await load() } catch { /* ignore */ }
    }
  })
}

function deleteSelected() {
  if (!selected.value.length) return
  uni.showModal({
    title: '删除素材', content: `确定删除选中的 ${selected.value.length} 个素材？`, confirmColor: '#2fe0a8',
    success: async (res) => {
      if (!res.confirm) return
      try {
        await deleteAssets(selected.value)
        selected.value = []
        multi.value = false
        await load()
      } catch { uni.showToast({ icon: 'none', title: '删除失败' }) }
    }
  })
}

async function moveSelected(folder: FolderItem | null) {
  if (!selected.value.length) return
  try {
    await moveAssets(selected.value, folder ? folder.id : null)
    selected.value = []
    multi.value = false
    showFolders.value = false
    await load()
    uni.showToast({ icon: 'none', title: folder ? `已移动到 ${folder.name}` : '已移出文件夹' })
  } catch { uni.showToast({ icon: 'none', title: '移动失败' }) }
}
</script>

<template>
  <view class="page-shell assets-page">
    <view class="nav">
      <text class="nav-title">素材与作品</text>
      <view class="right-icons">
        <Icon name="filter" :size="21" @tap="showFolders = true" />
      </view>
    </view>

    <!-- 分类 -->
    <view class="tabs">
      <view v-for="t in tabs" :key="t" class="tab" @tap="switchTab(t)">
        <text class="tab-text" :class="{ on: tab === t }">{{ t }}</text>
        <view v-if="tab === t" class="underline" />
      </view>
    </view>

    <!-- 统计 -->
    <view class="stats card">
      <view class="stat"><text class="stat-label">我的作品</text><text class="stat-num">{{ stats.works }}</text></view>
      <view class="stat"><text class="stat-label">收藏</text><text class="stat-num">{{ stats.favorites }}</text></view>
      <view class="stat"><text class="stat-label">最近生成</text><text class="stat-num">{{ stats.recent }}</text></view>
      <view class="sort-btn" @tap="showFolders = true"><text>整理文件夹</text></view>
    </view>

    <!-- 当前文件夹 -->
    <view v-if="folderId !== null" class="folder-bar">
      <text class="folder-bar-text">文件夹：{{ folders.find(f => f.id === folderId)?.name || '未命名' }}</text>
      <text class="folder-bar-clear" @tap="pickFolder(null)">查看全部</text>
    </view>

    <!-- 双列作品流 -->
    <view v-if="shown.length" class="masonry">
      <view class="column">
        <view v-for="(a, i) in shown.filter((_, idx) => idx % 2 === 0)" :key="a.id"
          class="asset" :class="{ selected: selected.includes(a.id) }" :style="{ height: assetHeight(a.id) }" @tap="tapAsset(a)">
          <image v-if="a.type === 'image'" :src="a.url" class="asset-img" mode="aspectFill" />
          <view v-else class="asset-media" :class="'media-' + a.type">
            <Icon :name="assetIcon(a)" :size="34" :active="true" />
            <text class="asset-title">{{ a.title }}</text>
          </view>
          <view class="asset-foot">
            <view class="type-tag"><Icon :name="assetIcon(a)" :size="12" /><text>{{ a.type === 'image' ? '图片' : a.type === 'video' ? '视频' : a.type === 'audio' ? '音频' : '文档' }}</text></view>
            <view class="star-box" :class="{ checked: a.favorite }" @tap.stop="toggleFavorite(a)">
              <Icon name="star" :size="14" :active="a.favorite" />
            </view>
          </view>
          <text v-if="a.favorite" class="saved">已收藏</text>
          <view v-if="multi" class="check-badge" :class="{ on: selected.includes(a.id) }"><Icon name="check" :size="13" :active="selected.includes(a.id)" /></view>
        </view>
      </view>
      <view class="column">
        <view v-for="a in shown.filter((_, idx) => idx % 2 === 1)" :key="a.id"
          class="asset" :class="{ selected: selected.includes(a.id) }" :style="{ height: assetHeight(a.id) }" @tap="tapAsset(a)">
          <image v-if="a.type === 'image'" :src="a.url" class="asset-img" mode="aspectFill" />
          <view v-else class="asset-media" :class="'media-' + a.type">
            <Icon :name="assetIcon(a)" :size="34" :active="true" />
            <text class="asset-title">{{ a.title }}</text>
          </view>
          <view class="asset-foot">
            <view class="type-tag"><Icon :name="assetIcon(a)" :size="12" /><text>{{ a.type === 'image' ? '图片' : a.type === 'video' ? '视频' : a.type === 'audio' ? '音频' : '文档' }}</text></view>
            <view class="star-box" :class="{ checked: a.favorite }" @tap.stop="toggleFavorite(a)">
              <Icon name="star" :size="14" :active="a.favorite" />
            </view>
          </view>
          <text v-if="a.favorite" class="saved">已收藏</text>
          <view v-if="multi" class="check-badge" :class="{ on: selected.includes(a.id) }"><Icon name="check" :size="13" :active="selected.includes(a.id)" /></view>
        </view>
      </view>
    </view>

    <view v-if="shown.length" class="load-more" @tap="hasMore && !loadingMore && loadMore()">
      <text v-if="loadingMore" class="muted">加载中…</text>
      <text v-else-if="!hasMore" class="muted">没有更多了</text>
      <text v-else class="muted">上拉加载更多</text>
    </view>

    <view v-if="!shown.length && !loading" class="empty">
      <Icon name="folder" :size="40" />
      <text class="empty-text">还没有作品，去创作页生成第一张图吧</text>
    </view>

    <!-- 浮动操作条 -->
    <view class="action-bar">
      <template v-if="!multi">
        <view class="action" @tap="toggleMulti"><Icon name="check" :size="17" /><text>多选</text></view>
        <view class="action" @tap="upload"><Icon name="upload" :size="17" /><text>上传</text></view>
        <view class="action primary-action" @tap="newFolder"><Icon name="folderplus" :size="17" /><text>新建文件夹</text></view>
      </template>
      <template v-else>
        <view class="action" @tap="toggleMulti"><text>取消</text></view>
        <text class="sel-count">已选 {{ selected.length }}</text>
        <view class="action" @tap="showFolders = true"><Icon name="folder" :size="17" /><text>移动</text></view>
        <view class="action danger" @tap="deleteSelected"><Icon name="cut" :size="17" /><text>删除</text></view>
      </template>
    </view>

    <!-- 文件夹面板 -->
    <view v-if="showFolders" class="mask" @tap="showFolders = false" />
    <view v-if="showFolders" class="sheet">
      <view class="between sheet-head">
        <text class="sheet-title">{{ multi ? '移动所选素材' : '文件夹' }}</text>
        <text class="sheet-close" @tap="showFolders = false">关闭</text>
      </view>
      <view class="folder-row" @tap="multi ? moveSelected(null) : pickFolder(null)">
        <Icon name="folder" :size="18" /><text class="folder-name">全部素材（未分组）</text>
      </view>
      <view v-for="f in folders" :key="f.id" class="folder-row" @tap="multi ? moveSelected(f) : pickFolder(f)">
        <Icon name="folder" :size="18" />
        <text class="folder-name">{{ f.name }}</text>
        <text class="folder-count">{{ f.count }}</text>
        <text v-if="!multi" class="folder-del" @tap.stop="removeFolder(f)">删除</text>
      </view>
      <view class="folder-row new" @tap="showFolders = false; newFolder()">
        <Icon name="folderplus" :size="18" /><text class="folder-name">新建文件夹</text>
      </view>
    </view>

    <!-- 新建文件夹弹窗 -->
    <view v-if="showNewFolder" class="mask" @tap="showNewFolder = false" />
    <view v-if="showNewFolder" class="dialog">
      <text class="dialog-title">新建文件夹</text>
      <input v-model="folderName" class="dialog-input" placeholder="输入文件夹名称" placeholder-style="color:#7a8799" :maxlength="20" />
      <view class="dialog-actions">
        <view class="dialog-btn ghost" @tap="showNewFolder = false"><text>取消</text></view>
        <view class="dialog-btn primary" @tap="confirmNewFolder"><text>创建</text></view>
      </view>
    </view>

    <TabBar current="assets" />
  </view>
</template>

<style scoped>
/* 底部浮动操作条是 fixed（76px 起，高约 44px），单独留白避免压住最后一排作品 */
.assets-page { padding-bottom: calc(132px + env(safe-area-inset-bottom, 0px)); }
.right-icons { display: flex; align-items: center; gap: 16px; }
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
.folder-bar { display: flex; align-items: center; justify-content: space-between; margin-top: 12px; padding: 8px 12px; border-radius: 10px; background: rgba(47, 224, 168, .1); }
.folder-bar-text { font-size: 12px; color: #9fe8cf; }
.folder-bar-clear { font-size: 11px; color: #2fe0a8; }
.masonry { display: flex; gap: 10px; margin-top: 14px; }
.column { flex: 1; display: flex; flex-direction: column; gap: 10px; }
.asset { position: relative; overflow: hidden; border-radius: 14px; border: 1px solid rgba(255,255,255,.07); background: #111a2b; }
.asset.selected { border-color: #2fe0a8; box-shadow: 0 0 0 2px rgba(47,224,168,.35); }
.asset-img { width: 100%; height: 100%; display: block; }
.asset-media { width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 12px; box-sizing: border-box; }
.media-video { background: linear-gradient(150deg, #1d3a4c, #0b1622 70%); }
.media-audio { background: linear-gradient(150deg, #2a3a5c, #0d1424 70%); }
.media-document { background: linear-gradient(150deg, #24314a, #0a1220 70%); }
.asset-title { font-size: 10.5px; color: #9fb0c4; text-align: center; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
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
.check-badge { position: absolute; left: 8px; top: 8px; width: 20px; height: 20px; border-radius: 50%; background: rgba(10,20,35,.7); display: flex; align-items: center; justify-content: center; }
.check-badge.on { background: #2fe0a8; }
.load-more { display: flex; justify-content: center; padding: 16px 0 4px; }
.empty { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 70px 0; }
.empty-text { font-size: 12px; color: #8b97ab; }
.action-bar {
  position: fixed; left: 20px; right: 20px;
  bottom: calc(76px + env(safe-area-inset-bottom, 0px)); z-index: 90;
  display: flex; align-items: center; gap: 8px; padding: 10px;
  background: rgba(28, 37, 56, .94); border: 1px solid rgba(255,255,255,.09);
  border-radius: 999px; box-shadow: 0 8px 28px rgba(0,0,0,.4);
}
.action { display: flex; align-items: center; gap: 5px; font-size: 12px; color: #c6d2e0; padding: 6px 10px; border-radius: 999px; }
.primary-action { margin-left: auto; background: rgba(255,255,255,.08); }
.danger { margin-left: auto; color: #ff8a8a; }
.sel-count { font-size: 11px; color: #8b97ab; }
.mask { position: fixed; inset: 0; z-index: 200; background: rgba(4, 8, 15, .55); }
.sheet {
  position: fixed; left: 16px; right: 16px; bottom: 96px; z-index: 210;
  max-height: 52vh; overflow-y: auto; padding: 16px; box-sizing: border-box;
  background: #1b2333; border: 1px solid rgba(255,255,255,.12); border-radius: 18px;
}
.sheet-head { margin-bottom: 8px; }
.sheet-title { font-size: 15px; font-weight: 700; }
.sheet-close { font-size: 12px; color: #8b97ab; }
.folder-row { display: flex; align-items: center; gap: 10px; padding: 12px 4px; border-bottom: 1px solid rgba(255,255,255,.06); }
.folder-name { font-size: 13px; color: #eef3f8; flex: 1; }
.folder-count { font-size: 11px; color: #8b97ab; }
.folder-del { font-size: 11px; color: #ff8a8a; margin-left: 10px; }
.folder-row.new { color: #2fe0a8; }
.dialog {
  position: fixed; left: 50%; top: 50%; transform: translate(-50%, -50%); z-index: 230;
  width: 82%; max-width: 340px; padding: 20px; box-sizing: border-box;
  background: #1b2333; border: 1px solid rgba(255,255,255,.14); border-radius: 18px;
}
.dialog-title { font-size: 16px; font-weight: 700; display: block; margin-bottom: 14px; }
.dialog-input { height: 42px; padding: 0 12px; font-size: 13px; box-sizing: border-box; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.14); border-radius: 10px; }
.dialog-actions { display: flex; gap: 10px; margin-top: 18px; }
.dialog-btn { flex: 1; height: 38px; line-height: 38px; text-align: center; border-radius: 999px; font-size: 13px; }
.dialog-btn.ghost { border: 1px solid rgba(255,255,255,.16); color: #c6d2e0; }
.dialog-btn.primary { background: linear-gradient(95deg, #36e6b0, #2ecbc0); color: #05231b; font-weight: 700; }
</style>
