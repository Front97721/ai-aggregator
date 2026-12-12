<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import Icon from '../../components/Icon.vue'
import { DEMO_PHONE, DEMO_PASSWORD } from '../../config'
import { fetchMe, goAfterLogin, login, register } from '../../api/auth'
import { getToken } from '../../api/request'
import { validateLogin, validateRegister } from '../../utils/validate'

type Mode = 'login' | 'register'

const mode = ref<Mode>('login')
const account = ref('')
const password = ref('')
const confirm = ref('')
const showPwd = ref(false)
const agreed = ref(false)
const loading = ref(false)
const errMsg = ref('')
const redirect = ref('')

const isLogin = computed(() => mode.value === 'login')
const submitText = computed(() => loading.value ? '请稍候…' : (isLogin.value ? '登录' : '注册并登录'))

onLoad(async (options) => {
  if (options?.redirect) redirect.value = decodeURIComponent(String(options.redirect))
  // 已持有令牌时先向服务端校验有效性，有效则直接进入应用，失效则由请求层清态并留在登录页
  if (getToken()) {
    try {
      await fetchMe()
      goAfterLogin(redirect.value)
    } catch { /* 401 已统一处理 */ }
  }
})

function fail(msg: string) {
  errMsg.value = msg
  uni.showToast({ title: msg, icon: 'none' })
}

function switchMode(next: Mode) {
  if (loading.value) return
  mode.value = next
  errMsg.value = ''
}

function fillDemo() {
  mode.value = 'login'
  account.value = DEMO_PHONE
  password.value = DEMO_PASSWORD
  confirm.value = DEMO_PASSWORD
  agreed.value = true
  errMsg.value = ''
}

async function submit() {
  if (loading.value) return
  const msg = isLogin.value
    ? validateLogin(account.value, password.value)
    : validateRegister(account.value, password.value, confirm.value)
  if (msg) return fail(msg)
  if (!agreed.value) return fail('请先阅读并同意用户协议与隐私政策')
  loading.value = true
  errMsg.value = ''
  try {
    if (isLogin.value) await login(account.value.trim(), password.value)
    else await register(account.value.trim(), password.value)
    uni.showToast({ title: isLogin.value ? '登录成功' : '注册成功', icon: 'none' })
    setTimeout(() => goAfterLogin(redirect.value), 300)
  } catch (e) {
    fail(e instanceof Error ? e.message : '操作失败，请重试')
  } finally {
    loading.value = false
  }
}

function quickDemo() {
  fillDemo()
  submit()
}

function showAgreement(name: string) {
  uni.showToast({ title: `${name}（框架占位）`, icon: 'none' })
}
</script>

<template>
  <view class="login-shell">
    <!-- 品牌区 -->
    <view class="brand">
      <view class="logo"><text class="logo-text">AI</text></view>
      <text class="brand-title">AI 创作助手</text>
      <text class="brand-sub">一个应用，汇聚你的全部 AI 能力</text>
    </view>

    <!-- 表单卡片 -->
    <view class="panel card">
      <view class="tabs">
        <view class="tab" :class="{ 'tab-active': isLogin }" @tap="switchMode('login')">
          <text>登录</text>
          <view v-if="isLogin" class="tab-underline" />
        </view>
        <view class="tab" :class="{ 'tab-active': !isLogin }" @tap="switchMode('register')">
          <text>注册</text>
          <view v-if="!isLogin" class="tab-underline" />
        </view>
      </view>

      <view class="fields">
        <view class="field">
          <Icon name="user" :size="18" />
          <input
            class="field-input" type="text" v-model="account"
            placeholder="手机号或邮箱" placeholder-class="ph" :maxlength="120"
          />
        </view>
        <view class="field">
          <Icon name="shield" :size="18" />
          <input
            class="field-input" :password="!showPwd" v-model="password"
            placeholder="请输入密码（6-64 位）" placeholder-class="ph" :maxlength="64"
            @confirm="submit"
          />
          <text class="eye" @tap="showPwd = !showPwd">{{ showPwd ? '隐藏' : '显示' }}</text>
        </view>
        <view v-if="!isLogin" class="field">
          <Icon name="check" :size="18" />
          <input
            class="field-input" :password="!showPwd" v-model="confirm"
            placeholder="再次输入密码" placeholder-class="ph" :maxlength="64"
            @confirm="submit"
          />
        </view>
      </view>

      <view v-if="errMsg" class="error-tip">{{ errMsg }}</view>

      <view class="agreement">
        <view class="checkbox" :class="{ 'checkbox-on': agreed }" @tap="agreed = !agreed">
          <Icon v-if="agreed" name="check" :size="12" :active="true" />
        </view>
        <text class="agreement-text">我已阅读并同意</text>
        <text class="link" @tap="showAgreement('用户协议')">《用户协议》</text>
        <text class="agreement-text">与</text>
        <text class="link" @tap="showAgreement('隐私政策')">《隐私政策》</text>
      </view>

      <view class="btn-primary submit-btn" :class="{ 'btn-disabled': loading }" @tap="submit">{{ submitText }}</view>

      <view class="demo-box">
        <view class="demo-copy">
          <text class="demo-title">演示体验</text>
          <text class="demo-account">{{ DEMO_PHONE }} / {{ DEMO_PASSWORD }}</text>
        </view>
        <view class="demo-btn" @tap="quickDemo"><text>一键登录</text></view>
      </view>
      <view class="fill-line" @tap="fillDemo"><text>仅填充演示账号</text></view>
    </view>

    <text class="footer">登录即代表你同意平台服务条款 · AI 生成内容请合规使用</text>
  </view>
</template>

<style scoped>
.login-shell {
  min-height: 100vh; padding: 0 20px 32px; box-sizing: border-box;
  background:
    radial-gradient(120% 40% at 100% 0%, rgba(28, 86, 128, .40), transparent 62%),
    radial-gradient(80% 34% at 0% 5%, rgba(28, 96, 82, .28), transparent 70%),
    #0b0f1a;
  display: flex; flex-direction: column;
}
.brand { display: flex; flex-direction: column; align-items: center; padding-top: 13vh; padding-bottom: 30px; }
.logo {
  width: 64px; height: 64px; border-radius: 20px; margin-bottom: 16px;
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(140deg, #3ce9b4, #1fb8c9);
  box-shadow: 0 10px 30px rgba(47, 224, 168, .28);
}
.logo-text { color: #05231b; font-size: 24px; font-weight: 800; letter-spacing: -1px; }
.brand-title { font-size: 24px; font-weight: 700; letter-spacing: 1px; }
.brand-sub { font-size: 12px; color: var(--muted); margin-top: 8px; }

.panel { padding: 8px 18px 20px; background: rgba(20, 27, 42, .88); border-radius: 20px; }
.tabs { display: flex; height: 52px; border-bottom: 1px solid var(--line); }
.tab {
  flex: 1; display: flex; align-items: center; justify-content: center;
  position: relative; color: var(--muted); font-size: 15px;
}
.tab-active { color: var(--text); font-weight: 700; }
.tab-underline { position: absolute; bottom: 0; width: 34px; height: 3px; border-radius: 3px; background: var(--accent); }

.fields { margin-top: 18px; }
.field {
  display: flex; align-items: center; gap: 10px; height: 48px; padding: 0 14px;
  margin-bottom: 12px; border-radius: 12px;
  background: rgba(255, 255, 255, .055); border: 1px solid var(--line);
  box-sizing: border-box;
}
.field-input { flex: 1; height: 46px; font-size: 14px; color: var(--text); background: transparent; border: none; }
.ph { color: #6f7c90; font-size: 13px; }
.eye { color: var(--accent); font-size: 12px; flex-shrink: 0; }
.error-tip { color: #ff8a8a; font-size: 12px; margin: 2px 2px 10px; }

.agreement { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; margin: 6px 0 18px; }
.checkbox {
  width: 15px; height: 15px; border-radius: 4px; flex-shrink: 0;
  border: 1px solid rgba(255,255,255,.28); margin-right: 2px;
  display: flex; align-items: center; justify-content: center;
}
.checkbox-on { background: var(--accent-dim); border-color: var(--accent); }
.agreement-text { font-size: 11px; color: var(--muted); }
.link { font-size: 11px; color: var(--accent); }

.submit-btn { height: 46px; line-height: 46px; font-size: 15px; }
.btn-disabled { opacity: .65; }

.demo-box {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  margin-top: 18px; padding: 12px 14px; border-radius: 14px;
  background: rgba(47, 224, 168, .07); border: 1px solid rgba(47, 224, 168, .22);
}
.demo-copy { display: flex; flex-direction: column; gap: 4px; }
.demo-title { font-size: 12px; color: var(--accent); font-weight: 600; }
.demo-account { font-size: 11px; color: var(--muted); }
.demo-btn {
  padding: 7px 14px; border-radius: 999px; flex-shrink: 0;
  background: var(--accent-dim); border: 1px solid rgba(47,224,168,.45);
  color: var(--accent); font-size: 12px;
}
.fill-line { text-align: center; margin-top: 12px; color: #6f7c90; font-size: 11px; }
.footer { margin-top: auto; padding-top: 24px; text-align: center; color: #5c687c; font-size: 10px; }
</style>
