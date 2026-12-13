/** 模型目录相关接口与「配置自定义模型」的本地持久化。 */
import { request, ApiError } from './request'
import type { ModelItem, ProviderStatus, RemoteModels } from './types'

const CUSTOM_KEY = 'ai_agg_custom_models'
/** 自定义模型按能力隔离存储；text.chat 沿用旧键以兼容已有数据 */
function customKey(capability: string): string {
  return capability === 'text.chat' ? CUSTOM_KEY : `${CUSTOM_KEY}_${capability}`
}
/** 硅基流动官方模型 ID 形如 vendor/model-name */
const MODEL_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9][A-Za-z0-9._-]*$/

export function getProviderStatus(): Promise<ProviderStatus> {
  return request<ProviderStatus>({ url: '/models/status' })
}

export function getRemoteModels(): Promise<RemoteModels> {
  return request<RemoteModels>({ url: '/models/remote' })
}

export function isValidModelId(id: string): boolean {
  return MODEL_ID_RE.test(id.trim())
}

export function getCustomModelIds(capability = 'text.chat'): string[] {
  const list = uni.getStorageSync(customKey(capability)) as string[] | ''
  return Array.isArray(list) ? list : []
}

export function addCustomModel(id: string, capability = 'text.chat'): string[] {
  const list = getCustomModelIds(capability)
  if (!list.includes(id)) list.push(id)
  uni.setStorageSync(customKey(capability), list)
  return list
}

export function removeCustomModel(id: string, capability = 'text.chat'): string[] {
  const list = getCustomModelIds(capability).filter((x) => x !== id)
  uni.setStorageSync(customKey(capability), list)
  return list
}

/** 自定义模型转成下拉条目；未配置密钥时置灰但允许先配置。 */
export function customModelToItem(id: string, configured: boolean): ModelItem {
  return {
    id,
    displayName: id.split('/').pop() || id,
    vendor: '硅基流动 · 自定义',
    costTier: 'medium',
    speedTier: 'normal',
    quotaWeight: 3,
    available: configured,
    availableReason: configured ? undefined : '需先配置硅基流动密钥',
    description: '用户自定义模型',
    priceMultiplier: null,
    tag: '自定义'
  }
}

export function friendlyError(e: unknown): string {
  return e instanceof ApiError ? e.message : '操作失败，请稍后重试'
}
