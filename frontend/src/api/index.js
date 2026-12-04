// 后端接口大全：前端所有和后端打招呼的地方都集中在这里
import request from './request'

// ---------- 认证 ----------
export const loginApi = (username, password) =>
  request.post('/auth/login', { username, password })

export const registerApi = (username, password) =>
  request.post('/auth/register', { username, password })

export const changePasswordApi = (old_password, new_password) =>
  request.post('/auth/change-password', { old_password, new_password })

export const meApi = () => request.get('/auth/me')

// ---------- 会话 ----------
export const listSessionsApi = () => request.get('/sessions')

export const createSessionApi = (title = '新会话') =>
  request.post('/sessions', { title })

export const renameSessionApi = (id, title) =>
  request.patch(`/sessions/${id}`, { title })

export const deleteSessionApi = (id) => request.delete(`/sessions/${id}`)

export const sessionMessagesApi = (id) => request.get(`/sessions/${id}/messages`)

// ---------- 聊天 ----------
export const feedbackApi = (message_id, feedback) =>
  request.post('/chat/feedback', { message_id, feedback })

// 新会话欢迎页的推荐问题（后端按知识库版本缓存，重复调用不花钱）
export const suggestionsApi = () => request.get('/chat/suggestions')

// ---------- 知识库（仅管理员） ----------
export const uploadDocumentApi = (file, onProgress) => {
  const form = new FormData()
  form.append('file', file)
  return request.post('/knowledge/documents', form, {
    // 上传大文件时报告进度（处理进度另由轮询获取）
    onUploadProgress: (e) => onProgress?.(e.loaded, e.total)
  })
}

export const listDocumentsApi = () => request.get('/knowledge/documents')

export const documentDetailApi = (id) => request.get(`/knowledge/documents/${id}`)

export const deleteDocumentApi = (id) => request.delete(`/knowledge/documents/${id}`)

// 按链接抓取网页入库（后台下载网页并按 HTML 解析）
export const ingestUrlApi = (url) => request.post('/knowledge/documents/url', { url })

// ---------- 统计（仅管理员） ----------
export const statsOverviewApi = () => request.get('/stats/overview')

export const logsApi = (page = 1, size = 20) =>
  request.get('/logs', { params: { page, size } })
