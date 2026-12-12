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
