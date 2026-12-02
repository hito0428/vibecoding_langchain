// Vite 构建配置（前端工程化工具，负责开发调试和打包发布）
//
// - 开发模式：npm run dev 启动 5173 端口，把 /api 开头的请求代理转发给后端 8000 端口
//   （这样开发时前端后端分开跑，也不会有跨域问题）
// - 生产模式：npm run build 把页面打包输出到 ../backend/static，
//   之后由 FastAPI 直接托管——用户只启动一个程序、只开一个端口
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      // 用 @ 代替 src 目录，写导入路径更简洁
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: '../backend/static',
    emptyOutDir: true
  }
})
