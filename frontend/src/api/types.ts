/** 接口类型定义，对应后端 schemas.py。 */

export interface AuthUser {
  userId: number
  phone: string | null
  email: string | null
  tier: string
  createdAt?: string | null
}

export interface TokenResult {
  access_token: string
  token_type: string
  expiresIn: number
  user: AuthUser
}

export interface ModelItem {
  id: string
  displayName: string
  vendor: string
  costTier: 'low' | 'medium' | 'high'
  speedTier: 'fast' | 'normal'
  quotaWeight: number
  available: boolean
  availableReason?: string | null
  description?: string | null
  /** 下拉选择器右侧配额倍率，如 0.15（展示 0.15x） */
  priceMultiplier?: number | null
  /** 运营标签：配置驱动的可选标签，如「自定义」；取值由 providers.config.yaml 决定 */
  tag?: string | null
}

/** /models/status 返回的供应商连接状态，密钥始终脱敏。 */
export interface ProviderStatus {
  providerMode: string
  siliconflow: {
    configured: boolean
    maskedKey: string
    baseUrl: string
    hint: string
  }
}

export interface RemoteModels {
  provider: string
  models: string[]
  cached: boolean
}

export interface ModelList {
  capability: string
  defaultModelId: string | null
  models: ModelItem[]
}

export interface CreateTaskResult {
  taskId: string
  status: string
  modelId: string | null
  quotaCharged: number
}

export type TaskStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'rejected'

export interface TaskView {
  taskId: string
  status: TaskStatus
  capability: string
  modelId: string | null
  providerId: string | null
  output: { text?: string; files?: string[] } | null
  errorCode: string | null
  createdAt?: string
  finishedAt?: string
}

export interface QuotaItem {
  capability: string
  remaining: number
  resetAt: string | null
}

export interface QuotaResult {
  tier: string
  quotas: QuotaItem[]
}
