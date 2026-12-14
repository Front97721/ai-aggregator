<script setup lang="ts">
import { ref } from 'vue'
import Icon from '../../components/Icon.vue'
import { changePassword } from '../../api/app'
import { currentUser, logout } from '../../api/auth'
import { displayName } from '../../utils/validate'

const user = currentUser()
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const saving = ref(false)

function goBack() { uni.navigateBack() }

async function submit() {
  if (oldPassword.value.length < 6 || newPassword.value.length < 6) {
    uni.showToast({ icon: 'none', title: '密码至少 6 位' })
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    uni.showToast({ icon: 'none', title: '两次输入的新密码不一致' })
    return
  }
  saving.value = true
  try {
    await changePassword(oldPassword.value, newPassword.value)
    uni.showToast({ icon: 'none', title: '密码已修改' })
    oldPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
  } catch (e) {
    uni.showToast({ icon: 'none', title: (e as { message?: string }).message || '修改失败' })
  } finally { saving.value = false }
}

function onLogout() {
  uni.showModal({
    title: '退出登录', content: '确定退出当前账号？', confirmColor: '#2fe0a8',
    success: (res) => { if (res.confirm) logout() }
  })
}
</script>

<template>
  <view class="page-shell sub-page">
    <view class="sub-nav">
      <view class="back" @tap="goBack"><Icon name="chevron" :size="19" /></view>
      <text class="sub-title">账号安全</text>
    </view>

    <view class="account card">
      <view class="row">
        <view class="avatar"><text class="avatar-text">AI</text></view>
        <view class="account-info">
          <text class="account-name">{{ displayName(user) }}</text>
          <text class="account-meta">ID {{ user?.userId }} · {{ user?.tier === 'free' ? '免费版' : user?.tier }}</text>
        </view>
      </view>
    </view>

    <view class="form card">
      <text class="form-title">修改密码</text>
      <input v-model="oldPassword" class="input" password placeholder="当前密码" placeholder-style="color:#7a8799" :maxlength="64" />
      <input v-model="newPassword" class="input" password placeholder="新密码（6-64 位）" placeholder-style="color:#7a8799" :maxlength="64" />
      <input v-model="confirmPassword" class="input" password placeholder="确认新密码" placeholder-style="color:#7a8799" :maxlength="64" />
      <view class="btn-primary form-btn" :class="{ disabled: saving }" @tap="submit">{{ saving ? '保存中…' : '保存修改' }}</view>
    </view>

    <view class="btn-ghost logout" @tap="onLogout">退出登录</view>
  </view>
</template>

<style scoped>
.sub-nav { display: flex; align-items: center; gap: 10px; padding: 20px 0 16px; }
.back { width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.07); transform: rotate(180deg); }
.sub-title { font-size: 17px; font-weight: 600; }
.account { padding: 16px; background: rgba(20, 27, 42, .78); }
.avatar { width: 48px; height: 48px; border-radius: 50%; background: linear-gradient(140deg, #7ee8ff, #5b8cff); display: flex; align-items: center; justify-content: center; }
.avatar-text { font-size: 18px; font-weight: 700; color: #0b2340; }
.account-info { display: flex; flex-direction: column; gap: 6px; margin-left: 12px; }
.account-name { font-size: 15px; font-weight: 600; }
.account-meta { font-size: 11px; color: #8b97ab; }
.form { padding: 14px; margin-top: 12px; background: rgba(20, 27, 42, .78); }
.form-title { font-size: 13px; font-weight: 600; }
.input { height: 42px; margin-top: 10px; padding: 0 12px; box-sizing: border-box; font-size: 13px; background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.1); border-radius: 10px; }
.form-btn { margin-top: 14px; height: 42px; line-height: 42px; }
.form-btn.disabled { opacity: .6; }
.logout { margin-top: 18px; }
</style>
