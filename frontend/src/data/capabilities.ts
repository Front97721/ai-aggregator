/**
 * 能力清单：创作页大卡片、常用工具、工具页分组共用同一份数据源。
 * enabled 表示该能力已接入真实模型服务（当前：AI 对话、文生图）；
 * 未接入真实供应商的能力不会返回模拟结果，点击明确提示而非发出无效请求。
 */
export type GroupKey = 'image' | 'video' | 'text' | 'office'
export type ThemeKey = 'teal' | 'purple' | 'blue' | 'indigo'

export interface CapabilityItem {
  id: string
  name: string
  desc: string
  icon: string
  group: GroupKey
  theme: ThemeKey
  enabled: boolean
}

export const GROUPS: { key: GroupKey; label: string }[] = [
  { key: 'image', label: '图像创作' },
  { key: 'video', label: '视频处理' },
  { key: 'text', label: '文本生成' },
  { key: 'office', label: '办公编程' }
]

export const CATEGORY_TABS: { key: GroupKey | 'all'; label: string }[] = [
  { key: 'all', label: '全部' },
  { key: 'image', label: '图像' },
  { key: 'video', label: '视频' },
  { key: 'text', label: '文本' },
  { key: 'office', label: '办公' }
]

export const CAPABILITIES: CapabilityItem[] = [
  // 图像创作
  { id: 'image.text2img', name: '文生图', desc: '文字生成视觉作品', icon: 'image', group: 'image', theme: 'teal', enabled: true },
  { id: 'image.img2img', name: '图生图', desc: '参考图生成新画面', icon: 'images', group: 'image', theme: 'purple', enabled: false },
  { id: 'image.outpaint', name: '扩图', desc: '延展画面尺寸', icon: 'expand', group: 'image', theme: 'blue', enabled: false },
  { id: 'image.matte', name: '抠图', desc: '一键分离主体', icon: 'cut', group: 'image', theme: 'indigo', enabled: false },
  // 视频处理
  { id: 'video.text2video', name: '文生视频', desc: '文字生成动态视频', icon: 'videoplay', group: 'video', theme: 'blue', enabled: false },
  { id: 'video.img2video', name: '图生视频', desc: '图片生成动态视频', icon: 'video', group: 'video', theme: 'purple', enabled: false },
  { id: 'audio.tts', name: '配音', desc: '文本转语音旁白', icon: 'mic', group: 'video', theme: 'teal', enabled: false },
  { id: 'video.subtitle', name: '自动字幕', desc: '识别并生成字幕', icon: 'captions', group: 'video', theme: 'indigo', enabled: false },
  // 文本生成
  { id: 'text.chat', name: 'AI 助手', desc: '问答与创作对话', icon: 'sparkle', group: 'text', theme: 'teal', enabled: true },
  { id: 'text.prompt', name: '提示词优化', desc: '让生成效果更稳定', icon: 'wand', group: 'text', theme: 'purple', enabled: false },
  { id: 'text.rewrite', name: '文案改写', desc: '多风格润色重写', icon: 'edit', group: 'text', theme: 'blue', enabled: false },
  { id: 'text.summary', name: '总结摘要', desc: '长文提炼要点', icon: 'list', group: 'text', theme: 'indigo', enabled: false },
  // 办公编程
  { id: 'document.pdf_qa', name: 'PDF 问答', desc: '文档内容提问', icon: 'file', group: 'office', theme: 'teal', enabled: false },
  { id: 'code.helper', name: '代码助手', desc: '生成与解释代码', icon: 'code', group: 'office', theme: 'purple', enabled: false },
  { id: 'code.bugfix', name: 'Bug 诊断', desc: '定位并修复异常', icon: 'bug', group: 'office', theme: 'blue', enabled: false },
  { id: 'code.sql', name: 'SQL 生成', desc: '自然语言转查询', icon: 'database', group: 'office', theme: 'indigo', enabled: false }
]

/** 创作页 2×2 主能力卡片 */
export const FEATURED: CapabilityItem[] = [
  CAPABILITIES[0], CAPABILITIES[1], CAPABILITIES[4], CAPABILITIES[5]
]

/** 创作页「常用工具」两行宫格 */
export const COMMON_TOOLS: CapabilityItem[] = [
  CAPABILITIES[9], CAPABILITIES[8], CAPABILITIES[2], CAPABILITIES[3], CAPABILITIES[7],
  CAPABILITIES[6], CAPABILITIES[10], CAPABILITIES[11], CAPABILITIES[12], CAPABILITIES[13]
]

export function byGroup(group: GroupKey): CapabilityItem[] {
  return CAPABILITIES.filter(c => c.group === group)
}

/** 能力入口跳转：AI 助手走对话页，其余已接入能力走三段式任务页。 */
export function openCapability(item: CapabilityItem): void {
  if (item.id === 'text.chat') {
    uni.redirectTo({ url: '/pages/assistant/assistant' })
    return
  }
  if (item.enabled) {
    uni.navigateTo({ url: `/pages/task/task?capability=${item.id}` })
    return
  }
  uni.showToast({ title: `${item.name} 暂未接入真实模型服务`, icon: 'none' })
}
