// Markdown 渲染工具：把大模型的回答（可能含列表、表格等 Markdown 语法）渲染成漂亮的网页
// 安全要点：渲染前用 DOMPurify 消毒，防止恶意内容注入脚本（XSS 攻击防护）
import { marked } from 'marked'
import DOMPurify from 'dompurify'

marked.setOptions({ breaks: true, gfm: true }) // breaks: 换行即换行；gfm: 支持表格

export function renderMarkdown(text) {
  if (!text) return ''
  return DOMPurify.sanitize(marked.parse(text))
}
