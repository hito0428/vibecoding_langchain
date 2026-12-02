// SSE 流式请求封装的单元测试：验证请求参数正确、事件分发无误
// 用假的 fetch + 假流代替真实网络，不发真实请求
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { streamChat } from '../src/utils/sse'

const captured = vi.hoisted(() => ({ url: null, opts: null }))
let eventsText = '' // 每个测试先设置好"服务端会推什么"，再发起请求

// 把 [事件名, 数据] 列表拼成 SSE 文本
function sseText(blocks) {
  return blocks.map(([ev, data]) => `event: ${ev}\ndata: ${JSON.stringify(data)}\n\n`).join('')
}

// 自造一个"假流式响应"：模拟浏览器 fetch 返回的 response.body
// （不依赖测试环境有没有 ReadableStream，行为与浏览器一致：逐块读、读完返回 done）
function makeStreamResponse(chunks) {
  const encoder = new TextEncoder()
  const byteChunks = chunks.map((c) => encoder.encode(c))
  let i = 0
  return {
    ok: true,
    body: {
      getReader() {
        return {
          read: async () =>
            i < byteChunks.length
              ? { done: false, value: byteChunks[i++] }
              : { done: true, value: undefined }
        }
      }
    }
  }
}

function makeHandlers() {
  return {
    onSession: vi.fn(),
    onMeta: vi.fn(),
    onCitations: vi.fn(),
    onDelta: vi.fn(),
    onDone: vi.fn(),
    onError: vi.fn()
  }
}

beforeEach(() => {
  captured.url = null
  captured.opts = null
  eventsText = ''
  localStorage.setItem('token', 'test-token-123')
  vi.stubGlobal('fetch', vi.fn(async (url, opts) => {
    captured.url = url
    captured.opts = opts
    return makeStreamResponse(eventsText ? [eventsText] : [])
  }))
})

describe('SSE 流式请求', () => {
  it('发出 POST 请求并携带问题、会话和登录凭证', async () => {
    await streamChat('保温杯多少钱', 3, makeHandlers())
    expect(captured.url).toBe('/api/chat/stream')
    expect(captured.opts.method).toBe('POST')
    expect(JSON.parse(captured.opts.body)).toEqual({ question: '保温杯多少钱', session_id: 3 })
    expect(captured.opts.headers.Authorization).toBe('Bearer test-token-123')
  })

  it('新会话时 session_id 传 null', async () => {
    await streamChat('你好', null, makeHandlers())
    expect(JSON.parse(captured.opts.body).session_id).toBe(null)
  })

  it('delta 事件（打字机文本）分发给 onDelta', async () => {
    const h = makeHandlers()
    eventsText = sseText([['delta', { text: '你好' }]])
    await streamChat('q', null, h)
    expect(h.onDelta).toHaveBeenCalledWith('你好')
  })

  it('citations / meta / done 事件正确分发', async () => {
    const h = makeHandlers()
    eventsText = sseText([
      ['citations', [{ doc_name: '商品目录.md' }]],
      ['meta', { assistant_message_id: 9 }],
      ['done', { full_text: '完' }]
    ])
    await streamChat('q', null, h)
    expect(h.onCitations).toHaveBeenCalledWith([{ doc_name: '商品目录.md' }])
    expect(h.onMeta).toHaveBeenCalledWith({ assistant_message_id: 9 })
    expect(h.onDone).toHaveBeenCalledWith({ full_text: '完' })
  })

  it('error 事件分发给 onError', async () => {
    const h = makeHandlers()
    eventsText = sseText([['error', { message: '出错了' }]])
    await streamChat('q', null, h)
    expect(h.onError).toHaveBeenCalledWith('出错了')
  })

  it('连接返回 401 时提示"未登录"错误', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: false,
      body: null,
      json: async () => ({ detail: '未登录，请先登录' })
    })))
    const h = makeHandlers()
    await streamChat('q', null, h)
    expect(h.onError).toHaveBeenCalledWith('未登录，请先登录')
  })

  it('半个事件被分块传输时也能正确解析（跨块拼接）', async () => {
    // 模拟网络把一条事件拆成两个字节块到达：buffer 拼接逻辑必须正确
    const full = sseText([['delta', { text: '你好世界' }]])
    const cut = Math.floor(full.length / 2)
    vi.stubGlobal('fetch', vi.fn(async () => makeStreamResponse([full.slice(0, cut), full.slice(cut)])))
    const h = makeHandlers()
    await streamChat('q', null, h)
    expect(h.onDelta).toHaveBeenCalledWith('你好世界')
  })
})
