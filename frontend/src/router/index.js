// 路由表：定义"哪个网址显示哪个页面"，并做权限控制
import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
  { path: '/login', component: () => import('../views/LoginView.vue'), meta: { public: true } },
  { path: '/register', component: () => import('../views/RegisterView.vue'), meta: { public: true } },
  { path: '/', component: () => import('../views/ChatView.vue') },
  { path: '/knowledge', component: () => import('../views/KnowledgeView.vue'), meta: { admin: true } },
  { path: '/stats', component: () => import('../views/StatsView.vue'), meta: { admin: true } },
  { path: '/:pathMatch(.*)*', redirect: '/' }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 全局守卫：每次跳转页面前先过这道"安检门"
// - 未登录访问受保护页面 → 踢到登录页
// - 已登录访问登录/注册页 → 送回首页
// - 非管理员访问管理员页面 → 送回首页（双重保险，后端还会再校验一次）
router.beforeEach((to) => {
  const userStore = useUserStore()
  if (!to.meta.public && !userStore.token) return '/login'
  if (to.meta.public && userStore.token) return '/'
  if (to.meta.admin && userStore.user?.role !== 'admin') return '/'
  return true
})

export default router
