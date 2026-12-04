// Vitest 测试配置（前端单元测试专用）
// 注意：必须用独立的 vitest.config.js，否则 Vitest 会误用 vite.config.js（打包配置）找不到测试文件
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  // 挂上 Vue 插件：让 Vitest 能直接导入 .vue 组件文件（组件级测试需要）
  plugins: [vue()],
  test: {
    include: ['tests/**/*.test.js'],
    // jsdom = 在 Node 里模拟一个浏览器环境（测试用到 localStorage、DOM 消毒时需要）
    environment: 'jsdom',
    // 本机实测（2026-11-29）：forks/threads 模式必现 worker 内部状态未初始化错误，vmForks 正常
    pool: 'vmForks'
  }
})
