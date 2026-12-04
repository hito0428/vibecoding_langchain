/**
 * 聊天主界面（ChatView）发送逻辑测试
 *
 * 背景：2026-12-04 修过一个 bug——模板里写 @click="send"（不带括号）时，
 * Vue 会把鼠标点击事件对象当成参数传给 send，函数把事件对象当问题文字处理直接报错，
 * 表现为"点发送按钮没反应、按 Enter 也没反应"（修复方式：改为 send() 显式不传参）。
 * 本测试从用户视角验证三种发送方式都正常，防止该 bug 复发。
 *
 * 实现说明：不引入 @vue/test-utils，用 Vue 自带的 createApp 把组件挂到 jsdom 里，
 * 手动派发事件即可（与项目"少装依赖"的风格一致）。
 */
import { createApp, nextTick } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ElementPlus from 'element-plus'

// 模拟流式请求与后端接口（组件不碰真实网络）
vi.mock('../src/utils/sse', () => ({ streamChat: vi.fn().mockResolvedValue(undefined) }))
vi.mock('../src/api', () => ({
  listSessionsApi: vi.fn().mockResolvedValue([]),
  createSessionApi: vi.fn(),
  deleteSessionApi: vi.fn(),
  renameSessionApi: vi.fn(),
  sessionMessagesApi: vi.fn(),
  feedbackApi: vi.fn(),
  suggestionsApi: vi.fn().mockResolvedValue({ questions: ['保温杯多少钱？', '保修多久？'] })
}))

import { streamChat } from '../src/utils/sse'
import ChatView from '../src/views/ChatView.vue'

// jsdom 缺少的浏览器接口补齐（Element Plus 内部组件会用到）
class FakeResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
global.ResizeObserver = global.ResizeObserver || FakeResizeObserver
if (!window.matchMedia) {
  window.matchMedia = () => ({
    matches: false,
    addListener() {},
    removeListener() {},
    addEventListener() {},
    removeEventListener() {}
  })
}

let host

beforeEach(() => {
  vi.clearAllMocks()
  host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(ChatView)
  app.use(ElementPlus) // 与真实入口 main.js 一致：全局注册组件库
  app.mount(host)
})

function typeQuestion(text) {
  const ta = host.querySelector('textarea')
  ta.value = text
  ta.dispatchEvent(new Event('input')) // v-model 靠 input 事件同步
  return ta
}

function findSendButton() {
  return [...host.querySelectorAll('button')].find((b) => b.textContent.includes('发送'))
}

describe('ChatView 发送逻辑', () => {
  it('点击"发送"按钮能发出输入框里的问题', async () => {
    typeQuestion('保温杯多少钱？')
    await nextTick()
    const btn = findSendButton()
    expect(btn).toBeTruthy()
    btn.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()
    expect(streamChat).toHaveBeenCalledTimes(1)
    expect(streamChat.mock.calls[0][0]).toBe('保温杯多少钱？')
  })

  it('按 Enter 键能发出输入框里的问题', async () => {
    const ta = typeQuestion('台灯支持调色温吗？')
    await nextTick()
    ta.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }))
    await nextTick()
    expect(streamChat).toHaveBeenCalledTimes(1)
    expect(streamChat.mock.calls[0][0]).toBe('台灯支持调色温吗？')
  })

  it('点欢迎页推荐问题卡片直接发送该问题', async () => {
    // 等推荐问题接口返回并渲染出卡片
    await vi.waitFor(() => {
      expect(host.querySelector('.sugg-card')).toBeTruthy()
    })
    const card = [...host.querySelectorAll('.sugg-card')]
      .find((c) => c.textContent.includes('保温杯多少钱'))
    expect(card).toBeTruthy()
    card.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()
    expect(streamChat).toHaveBeenCalledTimes(1)
    expect(streamChat.mock.calls[0][0]).toBe('保温杯多少钱？')
  })
})
