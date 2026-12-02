<template>
  <div class="chat-layout">
    <!-- 左侧：会话列表 -->
    <SessionList
      :sessions="sessions"
      :current-id="currentSessionId"
      @select="switchSession"
      @create="newSession"
      @rename="renameSession"
      @remove="removeSession"
    />

    <!-- 右侧：消息区 + 输入框 -->
    <div class="chat-main">
      <div ref="scrollRef" class="msg-scroll">
        <el-empty v-if="!messages.length" description="开始提问吧！例如：保温杯多少钱？" />
        <MessageItem
          v-for="m in messages"
          :key="m.key"
          :message="m"
          @feedback="(f) => sendFeedback(m, f)"
        />
      </div>
      <div class="input-bar">
        <el-input
          v-model="draft"
          type="textarea"
          :rows="2"
          resize="none"
          placeholder="输入问题，Enter 发送 / Shift+Enter 换行"
          :disabled="streaming"
          @keydown.enter.exact.prevent="send"
        />
        <el-button type="primary" :loading="streaming" :disabled="!draft.trim()" @click="send">
          发送
        </el-button>
      </div>
      <!-- 实时状态提示：显示回答流水线进行到哪一步（也是排查问题的小助手） -->
      <div v-if="streamStatus" class="stream-status">⏳ {{ streamStatus }}</div>
    </div>
  </div>
</template>

<script setup>
// 聊天主界面：会话管理 + 流式问答（打字机）+ 引用展示 + 点赞点踩
import { nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createSessionApi,
  deleteSessionApi,
  feedbackApi,
  listSessionsApi,
  renameSessionApi,
  sessionMessagesApi
} from '../api'
import { streamChat } from '../utils/sse'
import SessionList from '../components/SessionList.vue'
import MessageItem from '../components/MessageItem.vue'

const sessions = ref([])
const currentSessionId = ref(null)
const messages = ref([])
const draft = ref('')
const streaming = ref(false)
const streamStatus = ref('') // 实时状态提示文字（空 = 不显示）
const scrollRef = ref(null)
let keySeq = 0 // 消息列表的本地唯一 key（流式更新用）
const nextKey = () => ++keySeq

function scrollToBottom() {
  nextTick(() => {
    if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
  })
}

// 保险丝：万一这次流式事件一个都没收到（内容为空），直接向服务器取回
// 已保存的完整回答并刷新列表——保证"不刷新页面也能看到结果"
async function ensureVisible(assistant) {
  if (assistant.content) return
  try {
    let sid = currentSessionId.value
    if (!sid) {
      // 连会话编号都没收到（新会话 + 流式事件全丢）：
      // 会话列表按最近更新排序，第一条就是刚创建的这个会话
      const list = await listSessionsApi()
      if (list.length) sid = list[0].id
    }
    if (!sid) return
    const msgs = await sessionMessagesApi(sid)
    messages.value = msgs.map((m) => ({ ...m, key: nextKey(), streaming: false }))
    if (!currentSessionId.value) currentSessionId.value = sid
    loadSessions() // 同步左侧会话列表
    scrollToBottom()
  } catch (e) {
    /* 取回失败就保持原样，不二次报错 */
  }
}

// ---------- 会话操作 ----------
async function loadSessions() {
  sessions.value = await listSessionsApi()
  // 首次进入自动打开最近一个会话
  if (sessions.value.length && currentSessionId.value === null) {
    switchSession(sessions.value[0].id)
  }
}

async function switchSession(id) {
  currentSessionId.value = id
  const msgs = await sessionMessagesApi(id)
  messages.value = msgs.map((m) => ({ ...m, key: nextKey(), streaming: false }))
  scrollToBottom()
}

async function newSession() {
  const s = await createSessionApi()
  sessions.value.unshift(s)
  currentSessionId.value = s.id
  messages.value = []
}

function renameSession(s) {
  ElMessageBox.prompt('请输入新的会话名称', '重命名', {
    inputValue: s.title,
    inputValidator: (v) => (v && v.trim() ? true : '名称不能为空')
  })
    .then(async ({ value }) => {
      const updated = await renameSessionApi(s.id, value.trim())
      s.title = updated.title
    })
    .catch(() => {})
}

function removeSession(s) {
  ElMessageBox.confirm(`确定删除会话「${s.title}」吗？其中的聊天记录也会一并删除。`, '删除确认', {
    type: 'warning'
  })
    .then(async () => {
      await deleteSessionApi(s.id)
      sessions.value = sessions.value.filter((x) => x.id !== s.id)
      if (currentSessionId.value === s.id) {
        currentSessionId.value = null
        messages.value = []
      }
    })
    .catch(() => {})
}

// ---------- 发送与流式接收 ----------
function send() {
  const q = draft.value.trim()
  if (!q || streaming.value) return
  draft.value = ''

  // 先在本地立刻显示用户消息和空的助手气泡（流式填充）
  // 关键：消息对象必须用 reactive() 包上"响应式外套"——
  // 直接修改裸对象的属性 Vue 察觉不到、界面不会更新（本项目踩过的坑）
  messages.value.push(reactive({ key: nextKey(), id: null, role: 'user', content: q }))
  const assistant = reactive({
    key: nextKey(), id: null, role: 'assistant', content: '',
    citations: [], feedback: null, streaming: true
  })
  messages.value.push(assistant)
  streaming.value = true
  streamStatus.value = '正在连接服务…'
  scrollToBottom()

  streamChat(q, currentSessionId.value, {
    onSession(data) {
      // 后端新建了会话：记录 id，同步左侧列表
      currentSessionId.value = data.session_id
      sessions.value.unshift({
        id: data.session_id, title: data.title, created_at: '', updated_at: ''
      })
    },
    onMeta(data) {
      currentSessionId.value = data.session_id
      assistant.id = data.assistant_message_id
      const userMsg = messages.value.find((m) => m.role === 'user' && !m.id)
      if (userMsg) userMsg.id = data.user_message_id
    },
    onCitations(data) {
      assistant.citations = data
      streamStatus.value = `已找到 ${data.length} 条参考资料，正在生成回答…`
    },
    onDelta(text) {
      assistant.content += text
      streamStatus.value = `正在生成回答（已收到 ${assistant.content.length} 字）…`
      scrollToBottom()
    },
    onDone(data) {
      assistant.streaming = false
      if (data.full_text && !assistant.content) assistant.content = data.full_text
      streaming.value = false
      streamStatus.value = '回答完成'
      setTimeout(() => {
        if (streamStatus.value === '回答完成') streamStatus.value = ''
      }, 3000)
      ensureVisible(assistant) // 保险丝
      loadSessions() // 刷新会话排序与标题
      scrollToBottom()
    },
    onError(msg) {
      assistant.streaming = false
      if (!assistant.content) assistant.content = msg || '回答失败，请稍后重试。'
      streaming.value = false
      streamStatus.value = '异常：' + (msg || '未知错误')
      ensureVisible(assistant) // 保险丝
      ElMessage.error(msg || '回答失败，请稍后重试')
    }
  }).catch(() => {})
}

// ---------- 反馈 ----------
function sendFeedback(m, f) {
  if (!m.id || m.feedback === f) return
  feedbackApi(m.id, f).then(() => {
    m.feedback = f
  })
}

onMounted(loadSessions)
</script>

<style scoped>
.chat-layout { flex: 1; display: flex; min-height: 0; }
.chat-main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.msg-scroll { flex: 1; overflow-y: auto; padding: 20px 24px; }
.input-bar {
  display: flex;
  gap: 10px;
  align-items: flex-end;
  padding: 12px 24px;
  background: #fff;
  border-top: 1px solid #e4e7ed;
}
.input-bar :deep(.el-textarea__inner) { font-size: 14px; line-height: 1.6; }
.input-bar .el-button { height: 54px; }
.stream-status {
  padding: 6px 24px 10px;
  font-size: 12px;
  color: #909399;
  background: #fff;
  border-top: none;
  text-align: center;
}
</style>
