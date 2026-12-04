// SSE 流式请求封装：处理"打字机"式问答
//
// 实现方式：用浏览器原生的 fetch + 流式读取（response.body），自己解析 SSE 事件。
// 不用第三方库、不用 EventSource（它只支持 GET 且不能带登录凭证），兼容性最稳。
//
// 后端事件序列：session → meta → citations → delta...(逐字) → done → title（出错则 error）
//   title 事件 = 会话自动命名结果（大模型提炼），在 done 之后到达
// 看门狗：25 秒内没收到任何事件（正常 1~3 秒必有）就判定连接异常并终止，
//         界面收到 onError 后会从服务器取回已保存的完整回答兜底显示。

/**
 * 发起流式问答请求
 * @param {string} question     问题内容
 * @param {number|null} sessionId 会话 id（null 表示新建会话）
 * @param {object} handlers     事件处理器：onSession / onMeta / onCitations / onDelta / onDone / onTitle / onError
 * @param {object} extra        附加请求体字段（如 { image: 'data:image/...' } 图片问答）
 */
export async function streamChat(question, sessionId, handlers, extra = {}) {
  const token = localStorage.getItem('token') || ''
  const controller = new AbortController()
  let lastEventAt = Date.now()
  let gotDone = false

  // 看门狗：每 5 秒检查一次，超过 25 秒毫无动静就主动终止（防无限等待）
  const watchdog = setInterval(() => {
    if (Date.now() - lastEventAt > 25000) controller.abort()
  }, 5000)
  // 总时长保险：超过 120 秒强制终止
  const hardTimer = setTimeout(() => controller.abort(), 120000)

  const isAbort = (err) => err && err.name === 'AbortError'

  try {
    // 1. 发请求（POST + 登录凭证；浏览器 fetch 天然支持流式读取响应体）
    let resp
    try {
      resp = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({ question, session_id: sessionId, ...extra }),
        signal: controller.signal
      })
    } catch (err) {
      handlers.onError?.(isAbort(err) ? '等待回答超时，已自动取回结果' : '网络异常，请确认服务已启动')
      return
    }

    // 2. 非 200（未登录/校验失败等）：读出错误原因交给页面提示
    if (!resp.ok || !resp.body) {
      let detail = '请求失败，请稍后重试'
      try {
        const data = await resp.json()
        detail = data.detail || detail
      } catch { /* 响应不是 JSON 时用默认文案 */ }
      handlers.onError?.(detail)
      return
    }

    // 3. 逐块读取响应，边收边解析 SSE 事件（打字机的源头）
    const reader = resp.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = '' // 跨块的半截事件先攒着

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        // SSE 事件以空行分隔，把完整的块逐个切出来处理
        let idx
        while ((idx = buffer.indexOf('\n\n')) !== -1) {
          const rawBlock = buffer.slice(0, idx)
          buffer = buffer.slice(idx + 2)
          lastEventAt = Date.now() // 收到事件就刷新看门狗

          let eventName = null
          let dataText = null
          for (const line of rawBlock.split('\n')) {
            if (line.startsWith('event: ')) eventName = line.slice(7)
            else if (line.startsWith('data: ')) dataText = line.slice(6)
          }
          if (!eventName || dataText == null) continue

          let data
          try {
            data = JSON.parse(dataText)
          } catch {
            data = dataText
          }

          switch (eventName) {
            case 'session':   handlers.onSession?.(data); break
            case 'meta':      handlers.onMeta?.(data); break
            case 'citations': handlers.onCitations?.(data); break
            case 'delta':     handlers.onDelta?.(data.text || ''); break
            case 'done':      gotDone = true; handlers.onDone?.(data); break
            case 'title':     handlers.onTitle?.(data); break
            case 'error':     handlers.onError?.(data.message || '回答失败'); break
          }
        }
      }
    } catch (err) {
      handlers.onError?.(isAbort(err) ? '等待回答超时，已自动取回结果' : '连接中断，请重试')
      return
    }

    // 4. 服务器提前断开（没等到 done 事件）：通知界面兜底取回已保存的回答
    if (!gotDone) {
      handlers.onError?.('回答中断，已自动取回结果')
    }
  } finally {
    clearInterval(watchdog)
    clearTimeout(hardTimer)
  }
}
