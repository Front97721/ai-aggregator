/** 统一请求封装：注入 JWT、错误码映射、模型列表本地缓存（7.3）。 */
import { API_BASE, ERROR_MESSAGES } from '../config'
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

export function request<T>(options: RequestOptions): Promise<T> {
  return new Promise((resolve, reject) => {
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
  })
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
