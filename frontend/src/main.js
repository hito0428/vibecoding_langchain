// 前端入口文件：把各个"零件"组装起来
// - Vue：页面框架
// - Element Plus：现成的界面组件库（按钮、表单、表格等，企业风外观）
// - Pinia：全局状态管理（存登录信息）
// - vue-router：页面路由（哪个地址显示哪个页面）
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn' // 组件库界面文字用中文
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })
app.mount('#app')
