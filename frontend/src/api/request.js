// axios 封装：统一的"发信员"
// - 每次请求自动附上登录凭证（token）
// - 收到 401（凭证过期）自动跳回登录页
// - 接口报错自动弹出提示，页面代码不用到处写错误处理
import axios from 'axios'
import { ElMessage } from 'element-plus'

const request = axios.create({
  baseURL: '/api',     // 所有请求都以 /api 开头（开发时由 Vite 代理到后端）
  timeout: 60000       // 60 秒超时（流式聊天接口不走这里，另有专门封装）
})

request.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

request.interceptors.response.use(
  (resp) => resp.data, // 直接返回 data，调用方少写一层
  (error) => {
    const status = error.response?.status
    const detail = error.response?.data?.detail || '请求失败，请稍后重试'
    if (status === 401) {
      // 凭证失效：清掉本地登录信息，跳回登录页
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      if (!location.pathname.startsWith('/login')) location.href = '/login'
    } else {
      ElMessage.error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    }
    return Promise.reject(error)
  }
)

export default request
