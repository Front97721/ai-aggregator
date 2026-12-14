/** 统一请求封装：JWT 注入、登录态失效处理、错误码映射、模型列表本地缓存（7.3）。 */
import { API_BASE, ERROR_MESSAGES } from '../config'
import type { AuthUser, ModelList } from './types'

const TOKEN_KEY = 'ai_agg_token'
export const USER_KEY = 'ai_agg_user'
const MODEL_CACHE_KEY = 'ai_agg_models_'
export const LOGIN_PAGE = '/pages/login/login'

export function getToken(): string {
  return uni.getStorageSync(TOKEN_KEY) || ''
}

export function setToken(token: string): void {
  uni.setStorageSync(TOKEN_KEY, token)
}

/** 本地缓存当前用户，供「我的」页首屏立即渲染，真实信息以 /auth/me 为准。 */
export function getCachedUser(): AuthUser | null {
  return (uni.getStorageSync(USER_KEY) as AuthUser) || null
}

export function setCachedUser(user: AuthUser): void {
  uni.setStorageSync(USER_KEY, user)
}

/** 清空登录态：token + 用户缓存；预留 ai_agg_prefs_ 前缀的用户维度偏好一并清理。 */
export function clearAuth(): void {
  uni.removeStorageSync(TOKEN_KEY)
  uni.removeStorageSync(USER_KEY)
  const info = uni.getStorageInfoSync()
  info.keys.forEach((key) => {
    if (key.startsWith('ai_agg_prefs_')) uni.removeStorageSync(key)
  })
}

export class ApiError extends Error {
  code: string
  constructor(code: string, message?: string) {
    super(message || ERROR_MESSAGES[code] || '请求失败')
    this.code = code
  }
}

interface RequestOptions {
  url: string
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: Record<string, unknown>
}

let navigating = false
/** 跳转登录页；已在登录页或正在跳转时直接返回，避免重复 reLaunch。 */
export function redirectToLogin(redirect = ''): void {
  // #ifdef H5
  if (typeof window !== 'undefined' && window.location.hash.indexOf('pages/login/login') >= 0) return
  // #endif
  const pages = typeof getCurrentPages === 'function' ? getCurrentPages() : []
  const current = pages.length ? '/' + (pages[pages.length - 1] as { route?: string }).route : ''
  if (current === LOGIN_PAGE || navigating) return
  navigating = true
  const url = LOGIN_PAGE + (redirect ? '?redirect=' + encodeURIComponent(redirect) : '')
  uni.reLaunch({ url, complete: () => { navigating = false } })
}

/** 确保有 JWT：未登录时统一跳登录页并拒绝请求。 */
export function ensureToken(): Promise<void> {
  if (getToken()) return Promise.resolve()
  redirectToLogin()
  return Promise.reject(new ApiError('AUTH_REQUIRED'))
}

export function request<T>(options: RequestOptions): Promise<T> {
  return ensureToken().then(() => new Promise<T>((resolve, reject) => {
    uni.request({
      url: API_BASE + options.url,
      method: options.method || 'GET',
      data: options.data,
      header: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${getToken()}`
      },
      success: (res) => {
        const status = res.statusCode
        const body = res.data as { code?: string; message?: string }
        if (status >= 200 && status < 300) {
          resolve(res.data as T)
        } else if (status === 401 || (body && body.code === 'AUTH_REQUIRED')) {
          clearAuth()
          redirectToLogin()
          reject(new ApiError('AUTH_REQUIRED'))
        } else if (body && body.code) {
          // 后端对校验类错误会给出更具体的中文提示（如视频时长/人脸占比），优先展示
          reject(new ApiError(body.code, body.message || ERROR_MESSAGES[body.code]))
        } else {
          reject(new ApiError('INTERNAL_ERROR'))
        }
      },
      fail: () => reject(new ApiError('NETWORK_ERROR', '网络连接失败'))
    })
  }))
}

/** 模型列表按 capability 维度本地缓存，配置变更靠定时刷新生效（7.3）。 */
export function getModelsCached(capability: string, force = false): Promise<ModelList> {
  const key = MODEL_CACHE_KEY + capability
  if (!force) {
    const cached = uni.getStorageSync(key) as ModelList | ''
    if (cached) return Promise.resolve(cached)
  }
  return request<ModelList>({ url: `/models?capability=${capability}` }).then((list) => {
    uni.setStorageSync(key, list)
    return list
  })
}
