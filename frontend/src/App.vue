<template>
  <div class="app-shell">
    <!-- 顶部导航：登录后才显示；管理员能看到"知识库管理/系统概览"，普通用户只有"智能问答"
         （这就是"权限隔离"在界面上的体现） -->
    <header v-if="showNav" class="top-bar">
      <div class="brand">🛒 电商知识库问答系统 <span class="ver">v1.5</span></div>
      <nav class="nav-links">
        <router-link to="/" class="nav-link" :class="{ active: route.path === '/' }">
          智能问答
        </router-link>
        <router-link
          v-if="isAdmin"
          to="/knowledge"
          class="nav-link"
          :class="{ active: route.path === '/knowledge' }"
        >
          知识库管理
        </router-link>
        <router-link
          v-if="isAdmin"
          to="/stats"
          class="nav-link"
          :class="{ active: route.path === '/stats' }"
        >
          系统概览
        </router-link>
      </nav>
      <div class="user-area">
        <span class="username">{{ username }}<i v-if="isAdmin" class="role-tag">管理员</i></span>
        <el-button link type="primary" @click="pwdDialog = true">修改密码</el-button>
        <el-button link type="primary" @click="logout">退出登录</el-button>
      </div>
    </header>
    <router-view />

    <!-- 修改密码弹窗 -->
    <el-dialog v-model="pwdDialog" title="修改密码" width="380px" :close-on-click-modal="false">
      <el-form label-width="80px" @submit.prevent="submitPwd">
        <el-form-item label="旧密码">
          <el-input v-model="pwdForm.old_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="确认新密码">
          <el-input v-model="pwdForm.confirm" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialog = false">取消</el-button>
        <el-button type="primary" :loading="pwdLoading" @click="submitPwd">确认修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
// 根组件：全局的"门面"——顶部导航条 + 页面切换区域 + 修改密码弹窗
import { computed, reactive, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from './stores/user'
import { changePasswordApi } from './api'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const isLoggedIn = computed(() => !!userStore.token)
const isAdmin = computed(() => userStore.user?.role === 'admin')
const username = computed(() => userStore.user?.username || '')
// 登录页、注册页不需要显示导航条
const showNav = computed(() => isLoggedIn.value && !['/login', '/register'].includes(route.path))

function logout() {
  userStore.logout()
  router.push('/login')
}

// ---------- 修改密码 ----------
const pwdDialog = ref(false)
const pwdLoading = ref(false)
const pwdForm = reactive({ old_password: '', new_password: '', confirm: '' })

async function submitPwd() {
  if (!pwdForm.old_password || !pwdForm.new_password) {
    ElMessage.warning('请填写完整')
    return
  }
  if (pwdForm.new_password.length < 6) {
    ElMessage.warning('新密码至少 6 位')
    return
  }
  if (pwdForm.new_password !== pwdForm.confirm) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  pwdLoading.value = true
  try {
    await changePasswordApi(pwdForm.old_password, pwdForm.new_password)
    pwdDialog.value = false
    pwdForm.old_password = pwdForm.new_password = pwdForm.confirm = ''
    ElMessage.success('密码修改成功，请重新登录')
    logout()
  } catch (e) {
    // 错误提示由拦截器统一处理
  } finally {
    pwdLoading.value = false
  }
}
</script>

<style>
/* 全局基础样式 */
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body, #app { height: 100%; }
body {
  font-family: 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', sans-serif;
  background: #f5f7fa;
  color: #303133;
}

.app-shell { height: 100%; display: flex; flex-direction: column; }

.top-bar {
  display: flex;
  align-items: center;
  gap: 32px;
  padding: 0 24px;
  height: 56px;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
  flex-shrink: 0;
}
.brand { font-size: 17px; font-weight: 700; color: #409eff; white-space: nowrap; }
.ver { font-size: 12px; font-weight: 400; color: #b3d8ff; margin-left: 4px; }
.nav-links { display: flex; gap: 8px; flex: 1; }
.nav-link {
  padding: 8px 14px;
  border-radius: 6px;
  color: #606266;
  text-decoration: none;
  font-size: 15px;
  transition: all 0.2s;
}
.nav-link:hover { color: #409eff; background: #ecf5ff; }
.nav-link.active { color: #409eff; background: #ecf5ff; font-weight: 600; }
.user-area { display: flex; align-items: center; gap: 10px; }
.username { font-size: 14px; color: #303133; }
.role-tag {
  font-style: normal;
  margin-left: 6px;
  font-size: 12px;
  color: #e6a23c;
  border: 1px solid #e6a23c;
  border-radius: 4px;
  padding: 0 5px;
}
</style>
