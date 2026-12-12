/** 统一请求封装：注入 JWT、错误码映射、模型列表本地缓存（7.3）。 */
import { API_BASE, ERROR_MESSAGES, DEMO_PHONE, DEMO_PASSWORD } from '../config'
import type { ModelList } from './types'

const TOKEN_KEY = 'ai_agg_token'
const MODEL_CACHE_KEY = 'ai_agg_models_'

export function getToken(): string {
  return uni.getStorageSync(TOKEN_KEY) || ''
}

export function setToken(token: string): void {
  uni.setStorageSync(TOKEN_KEY, token)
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

/** 自动登录（并发去重）：MVP 无登录页，首次请求前用演示账号换取 JWT。 */
let loginTask: Promise<void> | null = null
export function ensureToken(): Promise<void> {
  if (getToken()) return Promise.resolve()
  if (loginTask) return loginTask
  loginTask = new Promise<void>((resolve, reject) => {
    uni.request({
      url: API_BASE + '/auth/login',
      method: 'POST',
      header: { 'Content-Type': 'application/json' },
      data: { phone: DEMO_PHONE, password: DEMO_PASSWORD },
      success: (res) => {
        const body = res.data as { access_token?: string }
        if (res.statusCode >= 200 && res.statusCode < 300 && body?.access_token) {
          setToken(body.access_token)
          resolve()
        } else {
          loginTask = null
          reject(new ApiError('AUTH_REQUIRED'))
        }
      },
      fail: () => {
        loginTask = null
        reject(new ApiError('NETWORK_ERROR', '网络连接失败'))
      }
    })
  })
  return loginTask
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
        } else if (body && body.code) {
          reject(new ApiError(body.code, ERROR_MESSAGES[body.code] || body.message))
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
