/** 全局配置：H5 生产走同源子路径；App 端无同源，走公网 ECS 地址；H5 本地开发走 localhost:8000。 */
const PUBLIC_API = 'http://8.163.138.131/ai-agg/api/v1'
const PUBLIC_WS = 'ws://8.163.138.131/ai-agg/api/v1'

let apiBase = PUBLIC_API
let wsBase = PUBLIC_WS
// #ifdef H5
apiBase = import.meta.env.PROD ? `${import.meta.env.BASE_URL}api/v1` : 'http://localhost:8000/api/v1'
wsBase = import.meta.env.PROD
  ? `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${import.meta.env.BASE_URL}api/v1`
  : 'ws://localhost:8000/api/v1'
// #endif
export const API_BASE: string = apiBase
export const WS_BASE: string = wsBase

/** 错误码 → 统一中文提示（7.3：禁止直接展示后端英文错误）。 */
export const ERROR_MESSAGES: Record<string, string> = {
  AUTH_REQUIRED: '登录已过期，请重新登录',
  INVALID_CREDENTIALS: '账号或密码错误',
  INVALID_PARAMS: '参数格式不正确',
  ACCOUNT_EXISTS: '账号已存在，请直接登录',
  ACCOUNT_DISABLED: '账号已被禁用',
  INTERNAL_ERROR: '服务异常，请稍后重试',
  NETWORK_ERROR: '网络连接失败',
  QUOTA_EXCEEDED: '配额不足，请升级或购买用量包',
  QUOTA_CONCURRENCY_EXCEEDED: '同时进行中的任务过多，请稍后再试',
  CONTENT_REJECTED: '内容包含违规信息，请修改后再试',
  CONTENT_OUTPUT_REJECTED: '生成内容未通过安全审核，请调整提示词',
  CAPABILITY_NOT_FOUND: '该功能暂未开放',
  MODEL_NOT_FOUND: '所选模型不可用',
  MODEL_CAPABILITY_MISMATCH: '所选模型不适用于当前功能',
  MODEL_NOT_ALLOWED: '当前档位无权使用该模型',
  PROVIDER_UNAVAILABLE: '模型服务繁忙，请稍后重试或换一个模型',
  PROVIDER_NOT_CONFIGURED: '尚未配置硅基流动 API Key，请在后端 .env 填写 SILICONFLOW_API_KEY 后重启',
  PROVIDER_AUTH_FAILED: '硅基流动密钥无效或已过期，请重新创建',
  TASK_TIMEOUT: '任务超时，请重试',
  FILE_TOO_LARGE: '文件过大，请选择更小的文件',
  TASK_NOT_FOUND: '任务不存在'
}
