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
        <!-- 空会话欢迎页：logo + 大标题 + 知识库推荐问题（点击直接提问） -->
        <div v-if="!messages.length" class="welcome">
          <div class="welcome-logo">🛒</div>
          <h1 class="welcome-title">需要我帮你做什么？</h1>
          <p v-if="suggestions.length" class="welcome-sub">结合知识库内容，为你推荐这些问题：</p>
          <div class="welcome-cards">
            <div v-for="(q, i) in suggestions" :key="i" class="sugg-card" @click="send(q)">
              <span class="sugg-icon">{{ suggIcons[i] || '💬' }}</span>
              <span class="sugg-text">{{ q }}</span>
            </div>
          </div>
        </div>

        <MessageItem
          v-for="m in messages"
          :key="m.key"
          :message="m"
          @feedback="(f) => sendFeedback(m, f)"
        />
      </div>

      <!-- 输入区：圆角卡片式输入框（图片按钮 + 发送按钮） -->
      <div class="input-bar">
        <div class="input-box">
          <!-- 待发送图片预览（看图问答） -->
          <div v-if="imageData" class="image-preview">
            <img :src="imageData" alt="待发送图片" />
            <span class="img-remove" @click="removeImage">×</span>
          </div>
          <el-input
            v-model="draft"
            type="textarea"
            :rows="2"
            resize="none"
            placeholder="输入问题，Enter 发送 / Shift+Enter 换行"
            :disabled="streaming"
            @keydown.enter.exact.prevent="send()"
          />
          <div class="input-tools">
            <el-tooltip content="上传图片，大模型可以看图回答" placement="top">
              <button class="tool-btn" :disabled="streaming" @click="pickImageClick" title="上传图片">
                🖼️
              </button>
            </el-tooltip>
            <span class="input-hint">Enter 发送 · Shift+Enter 换行</span>
            <el-button
              type="primary"
              round
              :loading="streaming"
              :disabled="(!draft.trim() && !imageData) || streaming"
              @click="send()"
            >
              发送
            </el-button>
          </div>
        </div>
        <input ref="fileInputRef" type="file" accept="image/*" style="display: none" @change="onPickImage" />
      </div>
      <!-- 实时状态提示：显示回答流水线进行到哪一步（也是排查问题的小助手） -->
      <div v-if="streamStatus" class="stream-status">⏳ {{ streamStatus }}</div>
    </div>
  </div>
</template>

<script setup>
// 聊天主界面：会话管理 + 流式问答（打字机）+ 引用展示 + 点赞点踩 + 图片问答
import { nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createSessionApi,
  deleteSessionApi,
  feedbackApi,
  listSessionsApi,
  renameSessionApi,
  sessionMessagesApi,
  suggestionsApi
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
const suggestions = ref([])  // 欢迎页推荐问题（后端大模型生成 + 按知识库版本缓存）
const imageData = ref('')    // 待发送图片（data URL，空 = 没有图片）
const fileInputRef = ref(null)
const scrollRef = ref(null)
let keySeq = 0 // 消息列表的本地唯一 key（流式更新用）
const nextKey = () => ++keySeq

const suggIcons = ['💰', '📦', '🛠️', '🚚'] // 推荐问题卡片的小图标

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

// ---------- 欢迎页推荐问题 ----------
async function loadSuggestions() {
  try {
    const r = await suggestionsApi()
    if (Array.isArray(r.questions)) suggestions.value = r.questions
  } catch (e) {
    /* 推荐问题加载失败不影响正常聊天，欢迎页少几行而已 */
  }
}

// ---------- 图片上传（看图问答） ----------
function pickImageClick() {
  fileInputRef.value && fileInputRef.value.click()
}

function onPickImage(e) {
  const f = e.target.files && e.target.files[0]
  e.target.value = '' // 清空选择，允许连续选同一张图
  if (!f) return
  if (!f.type.startsWith('image/')) {
    ElMessage.warning('请选择图片文件（jpg/png/webp/gif）')
    return
  }
  if (f.size > 5 * 1024 * 1024) {
    ElMessage.warning('图片不能超过 5MB，请压缩后再试')
    return
  }
  const reader = new FileReader()
  reader.onload = () => { imageData.value = reader.result }
  reader.readAsDataURL(f)
}

function removeImage() {
  imageData.value = ''
}

// ---------- 发送与流式接收 ----------
function send(qOverride) {
  // 欢迎页推荐问题点击传入的问题，走同一个发送函数
  const q = (qOverride ?? draft.value).trim()
  const img = imageData.value
  // 只传了图片没打字：自动补一个看图问题
  const finalQ = q || (img ? '请看看这张图片，描述一下它的内容。' : '')
  if (!finalQ || streaming.value) return
  draft.value = ''
  imageData.value = '' // 图片随本次提问发出，清掉预览

  // 先在本地立刻显示用户消息和空的助手气泡（流式填充）
  // 关键：消息对象必须用 reactive() 包上"响应式外套"——
  // 直接修改裸对象的属性 Vue 察觉不到、界面不会更新（本项目踩过的坑）
  messages.value.push(reactive({ key: nextKey(), id: null, role: 'user', content: finalQ, image: img || null }))
  const assistant = reactive({
    key: nextKey(), id: null, role: 'assistant', content: '',
    citations: [], feedback: null, streaming: true
  })
  messages.value.push(assistant)
  streaming.value = true
  streamStatus.value = '正在连接服务…'
  scrollToBottom()

  streamChat(finalQ, currentSessionId.value, {
    onSession(data) {
      // 后端新建了会话：记录 id，同步左侧列表
      currentSessionId.value = data.session_id
      sessions.value.unshift({
        id: data.session_id, title: data.title, created_at: '', updated_at: ''
      })
    },
    onTitle(data) {
      // 大模型提炼的会话标题（在 done 事件之后到达）
      const s = sessions.value.find((x) => x.id === data.session_id)
      if (s) s.title = data.title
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
  }, img ? { image: img } : {}).catch(() => {})
}

// ---------- 反馈 ----------
function sendFeedback(m, f) {
  if (!m.id || m.feedback === f) return
  feedbackApi(m.id, f).then(() => {
    m.feedback = f
  })
}

onMounted(() => {
  loadSessions()
  loadSuggestions()
})
</script>

<style scoped>
.chat-layout { flex: 1; display: flex; min-height: 0; }
.chat-main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.msg-scroll { flex: 1; overflow-y: auto; padding: 20px 24px; }

/* ---------- 空会话欢迎页 ---------- */
.welcome {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px;
}
.welcome-logo {
  width: 76px;
  height: 76px;
  border-radius: 22px;
  background: linear-gradient(135deg, #409eff, #79bbff);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 40px;
  box-shadow: 0 8px 24px rgba(64, 158, 255, 0.35);
  margin-bottom: 18px;
}
.welcome-title {
  font-size: 26px;
  font-weight: 700;
  color: #1f2d3d;
  margin-bottom: 6px;
}
.welcome-sub { font-size: 14px; color: #909399; margin-bottom: 18px; }
.welcome-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  width: 100%;
  max-width: 660px;
}
.sugg-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 14px;
  color: #303133;
}
.sugg-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 14px rgba(64, 158, 255, 0.18);
  transform: translateY(-2px);
}
.sugg-icon { font-size: 18px; }
.sugg-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* ---------- 输入区：圆角卡片式输入框 ---------- */
.input-bar { padding: 12px 24px 16px; background: #f5f7fa; }
.input-box {
  max-width: 860px;
  margin: 0 auto;
  border: 1px solid #dcdfe6;
  border-radius: 16px;
  background: #fff;
  padding: 10px 14px 8px;
  box-shadow: 0 2px 10px rgba(0, 21, 41, 0.05);
  transition: border-color 0.2s, box-shadow 0.2s;
}
.input-box:focus-within {
  border-color: #409eff;
  box-shadow: 0 2px 12px rgba(64, 158, 255, 0.15);
}
/* 输入框本体去掉默认边框（外壳已经负责描边） */
.input-box :deep(.el-textarea__inner) {
  border: none;
  box-shadow: none;
  padding: 2px 2px 6px;
  font-size: 14px;
  line-height: 1.6;
}
.image-preview {
  position: relative;
  display: inline-block;
  margin: 2px 2px 8px;
}
.image-preview img {
  max-width: 120px;
  max-height: 120px;
  border-radius: 10px;
  display: block;
  border: 1px solid #e4e7ed;
}
.img-remove {
  position: absolute;
  top: -8px;
  right: -8px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #303133;
  color: #fff;
  font-size: 14px;
  line-height: 18px;
  text-align: center;
  cursor: pointer;
}
.input-tools {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-top: 2px;
}
.tool-btn {
  border: none;
  background: none;
  font-size: 20px;
  cursor: pointer;
  padding: 2px 6px;
  border-radius: 8px;
  transition: background 0.2s;
}
.tool-btn:hover:not(:disabled) { background: #ecf5ff; }
.tool-btn:disabled { cursor: not-allowed; opacity: 0.5; }
.input-hint { flex: 1; font-size: 12px; color: #c0c4cc; }

.stream-status {
  padding: 0 24px 10px;
  font-size: 12px;
  color: #909399;
  text-align: center;
}
</style>
