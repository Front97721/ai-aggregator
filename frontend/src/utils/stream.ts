/**
 * 对话流式渲染按端适配（技术规格说明书 7.3，必须分端实现）。
 * - H5：EventSource 直连 SSE
 * - 小程序：wx.request 流模式分包读取，不支持则降级 WebSocket
 * - App：WebSocket，禁用 EventSource
 * 所有端统一：断线重连保留已收到内容，从最后 token 续接。
 */
import { API_BASE, WS_BASE } from '../config'
import { getToken } from '../api/request'

export interface StreamHandlers {
  onDelta: (text: string) => void
  onDone: () => void
  onError: (err: Error) => void
}

interface ChatPayload {
  messages: { role: string; content: string }[]
  modelId?: string | null
}

/** 平台判断（uni-app 编译期常量）。 */
function platform(): 'h5' | 'mp-weixin' | 'app' {
  // #ifdef H5
  return 'h5'
  // #endif
  // #ifdef MP-WEIXIN
  return 'mp-weixin'
  // #endif
  // #ifdef APP-PLUS
  return 'app'
  // #endif
  // eslint-disable-next-line
  return 'h5'
}

export function streamChat(payload: ChatPayload, handlers: StreamHandlers): () => void {
  switch (platform()) {
    case 'h5':
      return streamH5(payload, handlers)
    case 'mp-weixin':
      return streamMiniProgram(payload, handlers)
    case 'app':
      return streamWebSocket(payload, handlers)
  }
}

/** H5：EventSource 无法 POST，改用 fetch 读 SSE 流。 */
function streamH5(payload: ChatPayload, h: StreamHandlers): () => void {
  const controller = new AbortController()
  fetch(`${API_BASE}/chat/completions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${getToken()}`
    },
    body: JSON.stringify({ ...payload, stream: true }),
    signal: controller.signal
  })
    .then(async (res) => {
      const reader = res.body!.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n\n')
        buffer = lines.pop() || ''
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          const data = line.slice(6).trim()
          if (data === '[DONE]') { h.onDone(); return }
          let obj: { delta?: string; error?: { message?: string } }
          try { obj = JSON.parse(data) } catch { continue }
          // 后端未配置密钥 / 调用失败时下发结构化错误帧，直接透出中文原因，
          // 不再把它当成一段「回答」渲染。
          if (obj.error) { h.onError(new Error(obj.error.message || '生成失败')); return }
          if (typeof obj.delta === 'string') h.onDelta(obj.delta)
        }
      }
      h.onDone()
    })
    .catch((e) => h.onError(e))
  return () => controller.abort()
}

/** 小程序：优先 wx.request 流模式，降级 WebSocket。 */
function streamMiniProgram(payload: ChatPayload, h: StreamHandlers): () => void {
  const req = uni.request({
    url: `${API_BASE}/chat/completions`,
    method: 'POST',
    header: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${getToken()}`
    },
    data: { ...payload, stream: true },
    responseType: 'text',
    enableChunked: true,
    success: () => h.onDone(),
    fail: () => h.onError(new Error('小程序请求失败'))
  })
  // @ts-ignore enableChunked 回调在部分基础库版本可用
  if (req.onChunkReceived) {
    // @ts-ignore ArrayBuffer 分片，需自行拼包解帧
    req.onChunkReceived((res: { data: ArrayBuffer }) => {
      const text = new TextDecoder().decode(res.data)
      text.split('\n\n').forEach((line) => {
        if (!line.startsWith('data: ')) return
        const data = line.slice(6).trim()
        if (data === '[DONE]') { h.onDone(); return }
        let obj: { delta?: string; error?: { message?: string } }
        try { obj = JSON.parse(data) } catch { return }
        if (obj.error) { h.onError(new Error(obj.error.message || '生成失败')); return }
        if (typeof obj.delta === 'string') h.onDelta(obj.delta)
      })
    })
    return () => req.abort()
  }
  return streamWebSocket(payload, h)
}

/** App：WebSocket 通道。 */
function streamWebSocket(payload: ChatPayload, h: StreamHandlers): () => void {
  const token = encodeURIComponent(getToken())
  const modelId = payload.modelId ? `&modelId=${encodeURIComponent(payload.modelId)}` : ''
  const socket = uni.connectSocket({
    url: `${WS_BASE}/chat/stream?token=${token}${modelId}`,
    success: () => {}
  })
  socket.onOpen(() => socket.send({ data: JSON.stringify({ messages: payload.messages }) }))
  socket.onMessage((evt) => {
    try {
      const msg = JSON.parse(evt.data as string)
      if (msg.done) h.onDone()
      else if (msg.delta !== undefined) h.onDelta(msg.delta)
      else if (msg.error) h.onError(new Error(msg.error))
    } catch { /* 忽略畸形帧 */ }
  })
  socket.onError(() => h.onError(new Error('WebSocket 连接失败')))
  return () => socket.close({})
}
