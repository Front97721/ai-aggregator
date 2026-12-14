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

/* ---------- 素材与作品 ---------- */
export type AssetType = 'image' | 'video' | 'audio' | 'document'

export interface AssetItem {
  id: number
  type: AssetType
  title: string
  url: string
  favorite: boolean
  folderId: number | null
  source: 'generated' | 'upload'
  capability: string | null
  createdAt: string | null
}

export interface AssetStats { works: number; favorites: number; recent: number }

export interface AssetList {
  items: AssetItem[]
  stats: AssetStats
  page: number
  pageSize: number
  hasMore: boolean
}

export interface FolderItem { id: number; name: string; count: number; createdAt: string | null }

/* ---------- AI 助手会话 ---------- */
export interface ConversationItem {
  id: number
  title: string
  modelId: string | null
  updatedAt: string | null
}

export interface ConversationMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  createdAt: string | null
}

export interface ConversationDetail extends ConversationItem {
  messages: ConversationMessage[]
}

/* ---------- 我的 ---------- */
export interface PromptFavorite { id: number; title: string; content: string; createdAt: string | null }
export interface FeedbackItem { id: number; content: string; contact: string | null; createdAt: string | null }
export interface OrderItem {
  id: number
  orderNo: string
  title: string
  amount: number
  quotaGranted: number
  status: string
  createdAt: string | null
}
export interface QuotaPack { id: string; name: string; quota: number; price: number }
export interface UserStats { works: number; generations: number; favorites: number; quotaTotal: number }
export interface ModelPrefItem { capability: string; name: string; modelId: string | null }

/* ---------- 消息中心 ---------- */
export type NotificationCategory = 'task' | 'quota' | 'system'

export interface NotificationItem {
  id: number
  category: NotificationCategory
  title: string
  content: string
  link: string | null
  isRead: boolean
  createdAt: string | null
}

export interface NotificationList {
  items: NotificationItem[]
  total: number
  unreadCount: number
  page: number
  pageSize: number
  hasMore: boolean
}

/* ---------- 数字人 ---------- */
export interface DigitalAvatar {
  id: number
  name: string
  imageUrl: string
  videoUrl: string
  durationSeconds: number
  createdAt: string | null
}

export interface DigitalVoice {
  id: number
  name: string
  voiceUri: string
  createdAt: string | null
}

export interface PresetVoice { name: string; uri: string }

export interface DigitalHumanJob {
  id: number
  avatarId: number
  avatarUrl: string
  voiceName: string
  script: string
  audioUrl: string
  videoUrl: string
  status: string
  createdAt: string | null
}
