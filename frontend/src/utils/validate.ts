/** 登录表单的确定性校验规则（纯函数，前后端口径一致）。 */
import type { AuthUser } from '../api/types'

export const PHONE_RE = /^1[3-9]\d{9}$/
export const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
export const PASSWORD_MIN = 6
export const PASSWORD_MAX = 64

export interface AccountPayload { phone?: string; email?: string }

/** 账号字符串 → 后端字段；不符合手机号/邮箱格式时返回 null。 */
export function accountPayload(account: string): AccountPayload | null {
  const value = account.trim()
  if (PHONE_RE.test(value)) return { phone: value }
  if (EMAIL_RE.test(value)) return { email: value }
  return null
}

/** 返回空串表示校验通过，否则返回中文错误提示。 */
export function validateLogin(account: string, password: string): string {
  if (!account.trim()) return '请输入手机号或邮箱'
  if (!accountPayload(account)) return '请输入正确的手机号或邮箱'
  if (!password) return '请输入密码'
  if (password.length < PASSWORD_MIN || password.length > PASSWORD_MAX) return `密码需为 ${PASSWORD_MIN}-${PASSWORD_MAX} 位`
  return ''
}

export function validateRegister(account: string, password: string, confirm: string): string {
  const base = validateLogin(account, password)
  if (base) return base
  if (password !== confirm) return '两次输入的密码不一致'
  return ''
}

/** 账号脱敏：手机号保留前 3 后 4，邮箱保留首字符与域名。 */
export function maskAccount(value: string): string {
  if (PHONE_RE.test(value)) return value.slice(0, 3) + '****' + value.slice(7)
  const at = value.indexOf('@')
  if (at > 0) return value[0] + '****' + value.slice(at)
  return value
}

export function displayName(user: AuthUser | null): string {
  if (!user) return '未登录'
  return maskAccount(user.phone || user.email || `用户${user.userId}`)
}

export const TIER_LABEL: Record<string, string> = {
  free: '免费版',
  pro: 'Pro 会员',
  team: '团队版'
}
