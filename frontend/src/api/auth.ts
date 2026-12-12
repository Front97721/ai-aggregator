/** 认证服务：登录 / 注册 / 当前用户 / 退出登录（与 request.ts 单向依赖，避免循环）。 */
import { API_BASE, ERROR_MESSAGES } from '../config'
import { accountPayload } from '../utils/validate'
import type { AuthUser, TokenResult } from './types'
import {
  ApiError, clearAuth, getCachedUser, getToken, redirectToLogin, request,
  setCachedUser, setToken,
} from './request'

interface AuthBody { phone?: string; email?: string; password: string }

/** 认证请求不经过 ensureToken：此时用户尚未持有 JWT。 */
function postAuth(path: string, data: AuthBody): Promise<TokenResult> {
  return new Promise<TokenResult>((resolve, reject) => {
    uni.request({
      url: API_BASE + path,
      method: 'POST',
      header: { 'Content-Type': 'application/json' },
      data,
      success: (res) => {
        const body = res.data as TokenResult & { code?: string }
        if (res.statusCode >= 200 && res.statusCode < 300 && body.access_token) {
          resolve(body)
        } else {
          const code = body.code || 'INTERNAL_ERROR'
          reject(new ApiError(code, ERROR_MESSAGES[code]))
        }
      },
      fail: () => reject(new ApiError('NETWORK_ERROR', '网络连接失败'))
    })
  })
}

function saveSession(res: TokenResult): AuthUser {
  setToken(res.access_token)
  setCachedUser(res.user)
  return res.user
}

function authBody(account: string, password: string): Promise<AuthBody> {
  const payload = accountPayload(account)
  if (!payload) return Promise.reject(new ApiError('INVALID_PARAMS', '请输入正确的手机号或邮箱'))
  return Promise.resolve({ ...payload, password })
}

export function login(account: string, password: string): Promise<AuthUser> {
  return authBody(account, password).then((body) => postAuth('/auth/login', body)).then(saveSession)
}

export function register(account: string, password: string): Promise<AuthUser> {
  return authBody(account, password).then((body) => postAuth('/auth/register', body)).then(saveSession)
}

/** 校验服务端登录态，并刷新本地用户缓存；401 由 request.ts 统一处理。 */
export function fetchMe(): Promise<AuthUser> {
  return request<AuthUser>({ url: '/auth/me' }).then((user) => {
    setCachedUser(user)
    return user
  })
}

export function currentUser(): AuthUser | null {
  return getCachedUser()
}

/** 退出登录：先让服务端令牌失效，再清本地状态并回登录页（失败也清，避免卡在已登录态）。 */
export function logout(): Promise<void> {
  if (!getToken()) {
    clearAuth()
    redirectToLogin()
    return Promise.resolve()
  }
  return request<{ success: boolean }>({ url: '/auth/logout', method: 'POST' })
    .catch(() => ({ success: false }))
    .then(() => {
      clearAuth()
      redirectToLogin()
    })
}

/** 登录成功后的落地页：仅允许站内 /pages/ 路径，防止跳转参数被滥用。 */
export function goAfterLogin(redirect?: string): void {
  const target = redirect && redirect.startsWith('/pages/') ? redirect : '/pages/create/create'
  uni.reLaunch({ url: target })
}
