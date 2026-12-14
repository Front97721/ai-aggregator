<script setup lang="ts">
import { onHide, onShow } from '@dcloudio/uni-app'
import { getToken, redirectToLogin } from './api/request'

onShow(() => {
  uni.$aiPageHidden = false
  // 应用级登录守卫：无 JWT 时统一进入登录页，并带上原页面供登录后返回
  if (!getToken()) {
    const pages = typeof getCurrentPages === 'function' ? getCurrentPages() : []
    const current = pages.length ? '/' + (pages[pages.length - 1] as { route?: string }).route : ''
    redirectToLogin(current && current !== '/pages/login/login' ? current : '')
  }
})
onHide(() => { uni.$aiPageHidden = true })
</script>

<template>
  <slot />
</template>

<style>
/* ===== 全局主题：深色 + 青绿强调（对应 UI 设计稿） ===== */
page {
  --bg: #0b0f1a;
  --card: rgba(23, 31, 47, .82);
  --card-solid: #171f2f;
  --line: rgba(255, 255, 255, .08);
  --accent: #2fe0a8;
  --accent-dim: rgba(47, 224, 168, .14);
  --purple: #8b6cff;
  --blue: #3b8cff;
  --text: #eef3f8;
  --muted: #8b97ab;
  background: #0b0f1a;
  color: #eef3f8;
  font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
  font-size: 14px;
}
button { padding: 0; margin: 0; font-size: inherit; line-height: normal; background: none; color: inherit; }
button::after { border: none; }
input, textarea { color: #eef3f8; }

/* 页面容器：顶部双色光晕 + 深色底，底部留出自定导航栏空间 */
.page-shell {
  min-height: 100vh;
  padding: 0 16px 88px;
  box-sizing: border-box;
  background:
    radial-gradient(115% 34% at 100% 0%, rgba(28, 86, 128, .38), transparent 62%),
    radial-gradient(72% 26% at 0% 0%, rgba(28, 96, 82, .20), transparent 65%),
    #0b0f1a;
  background-attachment: fixed;
}
.nav { display: flex; align-items: center; justify-content: space-between; padding: 22px 0 16px; }
.nav-title { font-size: 22px; font-weight: 700; letter-spacing: .5px; }
.nav-actions { display: flex; align-items: center; gap: 16px; }

.card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 18px;
  box-sizing: border-box;
}
.section-title { display: block; font-size: 16px; font-weight: 600; margin: 22px 0 12px; }
.muted { color: var(--muted); font-size: 12px; }
.row { display: flex; align-items: center; }
.between { display: flex; align-items: center; justify-content: space-between; }

.btn-primary {
  background: linear-gradient(95deg, #36e6b0, #2ecbc0);
  color: #05231b; font-weight: 700; font-size: 14px;
  border-radius: 999px; border: none; height: 42px; line-height: 42px;
  text-align: center;
}
.btn-ghost {
  background: rgba(255, 255, 255, .06); color: #eef3f8;
  border: 1px solid var(--line); border-radius: 999px;
  height: 42px; line-height: 42px; text-align: center; font-size: 13px;
}
.chip {
  padding: 7px 14px; border-radius: 999px; font-size: 13px;
  color: var(--muted); background: rgba(255, 255, 255, .05);
  border: 1px solid transparent; white-space: nowrap;
}
.chip.active { color: var(--accent); border-color: rgba(47, 224, 168, .45); background: var(--accent-dim); }
.search-bar {
  display: flex; align-items: center; gap: 10px; height: 42px; padding: 0 14px;
  background: rgba(255, 255, 255, .055); border: 1px solid var(--line); border-radius: 14px;
}
.search-bar .ph { color: #6f7c90; font-size: 13px; }
</style>
