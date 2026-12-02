// Markdown 渲染工具的单元测试：重点验证"消毒"能力（防 XSS 注入攻击）
import { describe, it, expect } from 'vitest'
import { renderMarkdown } from '../src/utils/markdown'

describe('Markdown 渲染', () => {
  it('空内容返回空字符串', () => {
    expect(renderMarkdown('')).toBe('')
    expect(renderMarkdown(null)).toBe('')
  })

  it('加粗语法渲染成 HTML', () => {
    expect(renderMarkdown('价格是 **89.9 元**')).toContain('<strong>89.9 元</strong>')
  })

  it('列表语法渲染成列表', () => {
    const html = renderMarkdown('- 第一点\n- 第二点')
    expect(html).toContain('<li>')
  })

  it('表格语法渲染成表格（GFM）', () => {
    const html = renderMarkdown('| 名称 | 价格 |\n| --- | --- |\n| 保温杯 | 89.9 |')
    expect(html).toContain('<table>')
  })

  it('script 脚本被消毒清除（防 XSS）', () => {
    const html = renderMarkdown('你好<script>alert("xss")</script>')
    expect(html).not.toContain('<script')
    expect(html).not.toContain('alert("xss")')
  })

  it('onerror 事件属性被清除（防 XSS）', () => {
    const html = renderMarkdown('<img src=x onerror=alert(1)>')
    expect(html).not.toContain('onerror')
  })
})
