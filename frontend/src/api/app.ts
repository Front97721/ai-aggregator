/** 业务接口：素材、会话、提示词收藏、反馈、订单、统计、模型偏好。 */
import { API_BASE } from '../config'
import { ApiError, getToken, request } from './request'
import type {
  AssetItem, AssetList, ConversationDetail, ConversationItem, DigitalAvatar,
  DigitalHumanJob, DigitalVoice, FeedbackItem, FolderItem, ModelPrefItem,
  NotificationList, OrderItem, PresetVoice, PromptFavorite, QuotaPack, UserStats,
} from './types'

/* ---------- 上传 ---------- */
function uploadToServer(target: { filePath: string } | { file: File }): Promise<{ fileKey: string; url: string }> {
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url: API_BASE + '/files/upload',
      name: 'file',
      header: { Authorization: `Bearer ${getToken()}` },
      ...target,
      success: (res) => {
        try {
          const body = JSON.parse(res.data) as { fileKey?: string; url?: string; code?: string }
          if (res.statusCode >= 200 && res.statusCode < 300 && body.fileKey) {
            resolve({ fileKey: body.fileKey, url: body.url || '' })
          } else {
            reject(new ApiError(body.code || 'INTERNAL_ERROR'))
          }
        } catch {
          reject(new ApiError('INTERNAL_ERROR'))
        }
      },
      fail: () => reject(new ApiError('NETWORK_ERROR'))
    })
  })
}

export function uploadFile(filePath: string): Promise<{ fileKey: string; url: string }> {
  return uploadToServer({ filePath })
}

/** H5 页面内录音：直接把内存中的音频文件上传，无需先保存为本地文件。 */
export function uploadAudioFile(file: File): Promise<{ fileKey: string; url: string }> {
  return uploadToServer({ file })
}

/* ---------- 素材 ---------- */
export function listAssets(params: Record<string, string | number | boolean> = {}): Promise<AssetList> {
  const qs = Object.keys(params)
    .filter((k) => params[k] !== '' && params[k] !== undefined)
    .map((k) => `${k}=${encodeURIComponent(String(params[k]))}`)
    .join('&')
  return request<AssetList>({ url: '/assets' + (qs ? `?${qs}` : '') })
}

export function createAsset(data: { url: string; type: string; title?: string; folderId?: number | null }): Promise<AssetItem> {
  return request<AssetItem>({ url: '/assets', method: 'POST', data })
}

export function updateAsset(id: number, data: { favorite?: boolean; folderId?: number | null; title?: string }): Promise<AssetItem> {
  return request<AssetItem>({ url: `/assets/${id}`, method: 'PATCH', data })
}

export function deleteAssets(ids: number[]): Promise<{ success: boolean }> {
  return request({ url: '/assets/batch/delete', method: 'POST', data: { ids } })
}

export function moveAssets(ids: number[], folderId: number | null): Promise<{ success: boolean }> {
  return request({ url: '/assets/batch/move', method: 'POST', data: { ids, folderId } })
}

export function listFolders(): Promise<FolderItem[]> {
  return request<FolderItem[]>({ url: '/assets/folders' })
}
export function createFolder(name: string): Promise<FolderItem> {
  return request<FolderItem>({ url: '/assets/folders', method: 'POST', data: { name } })
}
export function deleteFolder(id: number): Promise<{ success: boolean }> {
  return request({ url: `/assets/folders/${id}`, method: 'DELETE' })
}

/* ---------- AI 助手会话 ---------- */
export function listConversations(): Promise<ConversationItem[]> {
  return request<ConversationItem[]>({ url: '/chat/conversations' })
}
export function createConversation(data: { title?: string; modelId?: string | null }): Promise<ConversationDetail> {
  return request<ConversationDetail>({ url: '/chat/conversations', method: 'POST', data })
}
export function getConversation(id: number): Promise<ConversationDetail> {
  return request<ConversationDetail>({ url: `/chat/conversations/${id}` })
}
export function appendMessage(id: number, data: { role: 'user' | 'assistant'; content: string; modelId?: string | null }) {
  return request<{ id: number }>({ url: `/chat/conversations/${id}/messages`, method: 'POST', data })
}
export function deleteConversation(id: number): Promise<{ success: boolean }> {
  return request({ url: `/chat/conversations/${id}`, method: 'DELETE' })
}

/* ---------- 我的 ---------- */
export function getMyStats(): Promise<UserStats> {
  return request<UserStats>({ url: '/me/stats' })
}
export function listOrders(): Promise<OrderItem[]> {
  return request<OrderItem[]>({ url: '/me/orders' })
}
export function listQuotaPacks(): Promise<QuotaPack[]> {
  return request<QuotaPack[]>({ url: '/me/quota-packs' })
}
export function createOrder(packId: string): Promise<OrderItem> {
  return request<OrderItem>({ url: '/me/orders', method: 'POST', data: { packId } })
}
export function listPromptFavorites(): Promise<PromptFavorite[]> {
  return request<PromptFavorite[]>({ url: '/me/prompt-favorites' })
}
export function addPromptFavorite(content: string, title = ''): Promise<PromptFavorite> {
  return request<PromptFavorite>({ url: '/me/prompt-favorites', method: 'POST', data: { content, title } })
}
export function removePromptFavorite(id: number): Promise<{ success: boolean }> {
  return request({ url: `/me/prompt-favorites/${id}`, method: 'DELETE' })
}
export function listFeedback(): Promise<FeedbackItem[]> {
  return request<FeedbackItem[]>({ url: '/me/feedback' })
}
export function submitFeedback(content: string, contact = ''): Promise<FeedbackItem> {
  return request<FeedbackItem>({ url: '/me/feedback', method: 'POST', data: { content, contact } })
}
export function changePassword(oldPassword: string, newPassword: string): Promise<{ success: boolean }> {
  return request({ url: '/me/password', method: 'POST', data: { oldPassword, newPassword } })
}
export function listModelPrefs(): Promise<ModelPrefItem[]> {
  return request<ModelPrefItem[]>({ url: '/me/model-prefs/all' })
}
export function saveModelPref(capability: string, modelId: string): Promise<{ success: boolean }> {
  return request({ url: '/me/model-prefs', method: 'PUT', data: { capability, modelId } })
}

/* ---------- 消息中心 ---------- */
export function listNotifications(params: {
  page?: number; pageSize?: number; category?: string; unread?: boolean
} = {}): Promise<NotificationList> {
  const qs = Object.keys(params)
    .filter((k) => params[k as keyof typeof params] !== undefined)
    .map((k) => `${k}=${encodeURIComponent(String(params[k as keyof typeof params]))}`)
    .join('&')
  return request<NotificationList>({ url: '/me/notifications' + (qs ? `?${qs}` : '') })
}

export function getUnreadNotificationCount(): Promise<{ unreadCount: number }> {
  return request<{ unreadCount: number }>({ url: '/me/notifications/unread-count' })
}

export function markNotificationRead(id: number): Promise<{ success: boolean }> {
  return request({ url: `/me/notifications/${id}/read`, method: 'POST' })
}

export function markAllNotificationsRead(): Promise<{ success: boolean }> {
  return request({ url: '/me/notifications/read-all', method: 'POST' })
}

/* ---------- 数字人 ---------- */
export function listDigitalAvatars(): Promise<DigitalAvatar[]> {
  return request<DigitalAvatar[]>({ url: '/digital/avatars' })
}
export function createDigitalAvatar(name: string, fileKey: string): Promise<DigitalAvatar> {
  return request<DigitalAvatar>({ url: '/digital/avatars', method: 'POST', data: { name, fileKey } })
}
export function deleteDigitalAvatar(id: number): Promise<{ success: boolean }> {
  return request({ url: `/digital/avatars/${id}`, method: 'DELETE' })
}

export function listDigitalVoices(): Promise<DigitalVoice[]> {
  return request<DigitalVoice[]>({ url: '/digital/voices' })
}
export function listPresetVoices(): Promise<PresetVoice[]> {
  return request<PresetVoice[]>({ url: '/digital/preset-voices' })
}
export function createDigitalVoice(name: string, fileKey: string, refText: string): Promise<DigitalVoice> {
  return request<DigitalVoice>({ url: '/digital/voices', method: 'POST', data: { name, fileKey, refText } })
}
export function deleteDigitalVoice(id: number): Promise<{ success: boolean }> {
  return request({ url: `/digital/voices/${id}`, method: 'DELETE' })
}

export function createDigitalHuman(data: {
  avatarId: number; voiceUri: string; voiceName: string; script: string
}): Promise<DigitalHumanJob> {
  return request<DigitalHumanJob>({ url: '/digital/human', method: 'POST', data })
}
/** 语音驱动：录音/上传音频驱动已选形象出片。 */
export function createDigitalHumanByVoice(data: {
  avatarId: number; audioFileKey: string
}): Promise<DigitalHumanJob> {
  return request<DigitalHumanJob>({ url: '/digital/human/voice', method: 'POST', data })
}
export function listDigitalHumanJobs(page = 1, pageSize = 10): Promise<DigitalHumanJob[]> {
  return request<DigitalHumanJob[]>({ url: `/digital/human?page=${page}&pageSize=${pageSize}` })
}
