/** 下拉模型选择器的展示规则（纯函数，便于单测与三端复用）。
 *  形态对齐设计稿：档位图标 + 模型名 + 运营标签 + 右侧倍率 + 选中打勾。
 */
import type { ModelItem } from '../api/types'

/** 设计稿三档：快速=闪电、均衡=圆环、极致=钻石。 */
export const MODE_ICONS: Record<string, string> = {
  快速: 'bolt',
  均衡: 'balance',
  极致: 'diamond'
}

/** 其余模型按 ID 稳定哈希分配图标，避免刷新后跳变。 */
const MODEL_ICONS = ['sparkle', 'wand', 'image', 'star', 'crown', 'shield', 'images', 'cut']

export function iconFor(m: Pick<ModelItem, 'id' | 'displayName' | 'tag'>): string {
  if (m.tag === '自定义') return 'settings'
  if (MODE_ICONS[m.displayName]) return MODE_ICONS[m.displayName]
  let h = 0
  for (const ch of m.id) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return MODEL_ICONS[h % MODEL_ICONS.length]
}

export function rateText(m: Pick<ModelItem, 'priceMultiplier' | 'costTier'>): string {
  if (m.priceMultiplier !== null && m.priceMultiplier !== undefined) {
    return m.priceMultiplier.toFixed(2) + 'x'
  }
  return { low: '低消耗', medium: '中消耗', high: '高消耗' }[m.costTier] || ''
}

export function tagClass(tag: string): string {
  if (tag === '限时免费') return 'tag-free'
  if (tag === '订阅优先') return 'tag-sub'
  if (tag === '夜间限时' || tag === '夜间折扣') return 'tag-night'
  return 'tag-custom'
}
