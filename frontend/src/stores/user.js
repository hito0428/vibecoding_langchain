// 全局用户状态：登录凭证（token）和用户信息
// 存一份到 localStorage（浏览器本地存储），刷新页面也不丢
import { defineStore } from 'pinia'
import { loginApi, meApi } from '../api'

export const useUserStore = defineStore('user', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    user: JSON.parse(localStorage.getItem('user') || 'null')
  }),
  getters: {
    isAdmin: (state) => state.user?.role === 'admin'
  },
  actions: {
    setAuth(token, user) {
      this.token = token
      this.user = user
      localStorage.setItem('token', token)
      localStorage.setItem('user', JSON.stringify(user))
    },
    // 登录：拿到 token 和用户信息后保存
    async login(username, password) {
      const data = await loginApi(username, password)
      this.setAuth(data.token, data.user)
    },
    // 刷新页面时向服务器确认登录状态（并更新最新用户信息）
    async fetchMe() {
      this.user = await meApi()
      localStorage.setItem('user', JSON.stringify(this.user))
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('token')
      localStorage.removeItem('user')
    }
  }
})
