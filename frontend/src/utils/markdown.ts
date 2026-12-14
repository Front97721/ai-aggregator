/**
 * 轻量 Markdown → HTML 渲染，供 <rich-text> 展示模型返回内容。
 * 只覆盖模型常用语法（标题 / 粗体 / 列表 / 分隔线 / 代码块 / 行内代码 / 链接）。
 * 样式全部内联：rich-text 注入的节点不受 scoped CSS 约束。
 */

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

const CODE_STYLE = 'padding:1px 5px;border-radius:5px;background:rgba(255,255,255,.08);color:#8ffbe0;font-size:12px'
const BOLD_STYLE = 'font-weight:700;color:#eef3f8'
const LINK_STYLE = 'color:#2fe0a8;text-decoration:none'
const TEXT_STYLE = 'font-size:13px;line-height:1.85;color:#c7d2df'
const BULLET_STYLE = 'display:flex;gap:7px;margin:4px 0;font-size:13px;line-height:1.75;color:#c7d2df'
const BULLET_DOT_STYLE = 'color:#2fe0a8;flex-shrink:0'
const HR_STYLE = 'height:1px;margin:14px 0;background:rgba(255,255,255,.1)'

/** 行内语法：行内代码、粗体、链接。 */
function renderInline(raw: string): string {
  let text = escapeHtml(raw)
  const codes: string[] = []
  text = text.replace(/`([^`]+)`/g, (_match, code: string) => {
    codes.push(`<span style="${CODE_STYLE}">${code}</span>`)
    return `\u0000${codes.length - 1}\u0000`
  })
  text = text.replace(/\*\*(.+?)\*\*/g, `<span style="${BOLD_STYLE}">$1</span>`)
  text = text.replace(
    /\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,
    `<a href="$2" style="${LINK_STYLE}">$1</a>`
  )
  return text.replace(/\u0000(\d+)\u0000/g, (_m, index: string) => codes[Number(index)] || '')
}

const HEADING_SIZES = [20, 18, 16.5, 15, 14, 14]

export function renderMarkdown(source: string): string {
  const lines = (source || '').replace(/\r\n/g, '\n').split('\n')
  const blocks: string[] = []
  let paragraph: string[] = []
  let inCode = false
  let codeBuffer: string[] = []

  const flushParagraph = () => {
    if (!paragraph.length) return
    const content = paragraph.map((line) => renderInline(line)).join('<br/>')
    blocks.push(`<div style="${TEXT_STYLE};margin:8px 0">${content}</div>`)
    paragraph = []
  }

  for (const line of lines) {
    if (/^\s*```/.test(line)) {
      if (inCode) {
        blocks.push(
          `<div style="margin:10px 0;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08)">`
          + `<pre style="margin:0;font-size:12px;line-height:1.65;color:#b8d8c8;white-space:pre-wrap;word-break:break-word">${escapeHtml(codeBuffer.join('\n'))}</pre></div>`
        )
        codeBuffer = []
        inCode = false
      } else {
        flushParagraph()
        inCode = true
      }
      continue
    }
    if (inCode) {
      codeBuffer.push(line)
      continue
    }

    if (!line.trim()) {
      flushParagraph()
      continue
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/)
    if (heading) {
      flushParagraph()
      const level = heading[1].length
      const size = HEADING_SIZES[level - 1] || 14
      const marginTop = level <= 2 ? 18 : 14
      blocks.push(
        `<div style="margin:${marginTop}px 0 6px;font-size:${size}px;font-weight:700;line-height:1.5;color:#eef3f8">${renderInline(heading[2])}</div>`
      )
      continue
    }

    if (/^\s*([-*_])\1{2,}\s*$/.test(line)) {
      flushParagraph()
      blocks.push(`<div style="${HR_STYLE}"></div>`)
      continue
    }

    const bullet = line.match(/^\s*[-*•]\s+(.*)$/)
    if (bullet) {
      flushParagraph()
      blocks.push(
        `<div style="${BULLET_STYLE}"><span style="${BULLET_DOT_STYLE}">•</span><span style="flex:1">${renderInline(bullet[1])}</span></div>`
      )
      continue
    }

    const ordered = line.match(/^\s*(\d+)[.、)]\s+(.*)$/)
    if (ordered) {
      flushParagraph()
      blocks.push(
        `<div style="${BULLET_STYLE}"><span style="${BULLET_DOT_STYLE}">${ordered[1]}.</span><span style="flex:1">${renderInline(ordered[2])}</span></div>`
      )
      continue
    }

    const quote = line.match(/^\s*>\s?(.*)$/)
    if (quote) {
      flushParagraph()
      blocks.push(
        `<div style="margin:6px 0;padding:6px 10px;border-left:2px solid rgba(47,224,168,.5);color:#a8b5c8;font-size:13px;line-height:1.7">${renderInline(quote[1])}</div>`
      )
      continue
    }

    paragraph.push(line.trim())
  }

  if (inCode && codeBuffer.length) {
    blocks.push(
      `<div style="margin:10px 0;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08)">`
      + `<pre style="margin:0;font-size:12px;line-height:1.65;color:#b8d8c8;white-space:pre-wrap;word-break:break-word">${escapeHtml(codeBuffer.join('\n'))}</pre></div>`
    )
  }
  flushParagraph()
  return blocks.join('')
}
