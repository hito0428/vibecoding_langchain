<template>
  <div class="msg-row" :class="message.role">
    <div class="avatar">{{ message.role === 'user' ? '🧑' : '🛒' }}</div>
    <div class="bubble-wrap">
      <!-- 用户上传的图片（看图问答，仅当轮有效、不存入历史） -->
      <img v-if="message.image" :src="message.image" class="msg-img" alt="用户上传的图片" />
      <!-- 助手回答用 Markdown 渲染（支持列表/表格），用户提问用纯文本 -->
      <div v-if="message.role === 'assistant'" class="bubble md-body" v-html="rendered"></div>
      <div v-else class="bubble user-bubble">{{ message.content }}</div>

      <!-- 流式输出中的闪烁光标（打字机效果） -->
      <span v-if="message.streaming" class="cursor">▍</span>

      <!-- 引用来源：点击展开查看每个片段来自哪篇文档 -->
      <el-collapse
        v-if="message.role === 'assistant' && message.citations && message.citations.length"
        class="cite-panel"
      >
        <el-collapse-item :title="`📖 引用来源（${message.citations.length}）`">
          <div v-for="(c, i) in message.citations" :key="i" class="cite-item">
            <div class="cite-head">
              <b>{{ c.doc_name || '未知文档' }}</b>
              <span class="cite-meta">
                <a v-if="c.source_url" :href="c.source_url" target="_blank" class="cite-link">查看原文 ↗</a>
                <span v-if="c.score != null" class="cite-score">相关度 {{ Number(c.score).toFixed(2) }}</span>
              </span>
            </div>
            <div class="cite-snippet">{{ c.snippet }}</div>
          </div>
        </el-collapse-item>
      </el-collapse>

      <!-- 点赞/点踩（回答完成后显示，状态持久化到数据库） -->
      <div v-if="message.role === 'assistant' && !message.streaming && message.content" class="feedback-row">
        <el-button
          size="small"
          text
          :type="message.feedback === 'up' ? 'primary' : 'default'"
          @click="$emit('feedback', 'up')"
        >👍 有帮助</el-button>
        <el-button
          size="small"
          text
          :type="message.feedback === 'down' ? 'danger' : 'default'"
          @click="$emit('feedback', 'down')"
        >👎 没帮助</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
// 一条消息气泡：用户消息靠右、助手消息靠左，带引用片段和反馈按钮
import { computed } from 'vue'
import { renderMarkdown } from '../utils/markdown'

const props = defineProps({
  message: { type: Object, required: true }
})
defineEmits(['feedback'])

const rendered = computed(() => renderMarkdown(props.message.content))
</script>

<style scoped>
.msg-row {
  display: flex;
  gap: 10px;
  margin-bottom: 18px;
}
.msg-row.user { flex-direction: row-reverse; }
.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #ecf5ff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}
.bubble-wrap { max-width: 76%; min-width: 0; }
.msg-img {
  max-width: 220px;
  max-height: 220px;
  border-radius: 8px;
  margin-bottom: 6px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.12);
}
.bubble {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
  line-height: 1.7;
  word-break: break-word;
  font-size: 14px;
}
.user-bubble { background: #409eff; color: #fff; }
.msg-row.user .bubble-wrap { display: flex; flex-direction: column; align-items: flex-end; }
.cursor { color: #409eff; font-weight: bold; animation: blink 1s infinite; }
@keyframes blink { 50% { opacity: 0; } }
.cite-panel {
  margin-top: 6px;
  background: #fafbfc;
  border-radius: 8px;
  --el-collapse-header-bg-color: #f5f7fa;
}
.cite-item { padding: 6px 8px; border-bottom: 1px dashed #e4e7ed; }
.cite-item:last-child { border-bottom: none; }
.cite-head { display: flex; justify-content: space-between; font-size: 13px; }
.cite-meta { display: flex; align-items: center; gap: 10px; }
.cite-link { color: #409eff; font-size: 12px; text-decoration: none; }
.cite-link:hover { text-decoration: underline; }
.cite-score { color: #909399; font-size: 12px; }
.cite-snippet {
  margin-top: 4px;
  font-size: 12px;
  color: #606266;
  background: #fff;
  border-left: 3px solid #409eff;
  padding: 6px 8px;
  border-radius: 4px;
  max-height: 90px;
  overflow-y: auto;
}
.feedback-row { margin-top: 6px; }
</style>
