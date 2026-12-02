<template>
  <div class="session-panel">
    <el-button type="primary" class="new-btn" @click="$emit('create')">＋ 新建会话</el-button>
    <div class="session-list">
      <div
        v-for="s in sessions"
        :key="s.id"
        class="session-item"
        :class="{ active: s.id === currentId }"
        @click="$emit('select', s.id)"
      >
        <div class="s-title">{{ s.title }}</div>
        <div class="s-actions">
          <el-icon class="s-icon" title="重命名" @click.stop="$emit('rename', s)"><Edit /></el-icon>
          <el-icon class="s-icon" title="删除" @click.stop="$emit('remove', s)"><Delete /></el-icon>
        </div>
      </div>
      <el-empty v-if="!sessions.length" description="暂无会话" :image-size="60" />
    </div>
  </div>
</template>

<script setup>
// 左侧会话列表：新建/切换/重命名/删除（每个用户看到的是自己的会话）
import { Edit, Delete } from '@element-plus/icons-vue'

defineProps({
  sessions: { type: Array, required: true },
  currentId: { type: [Number, null], default: null }
})
defineEmits(['select', 'create', 'rename', 'remove'])
</script>

<style scoped>
.session-panel {
  width: 260px;
  flex-shrink: 0;
  background: #fff;
  border-right: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
}
.new-btn { margin: 12px; }
.session-list { flex: 1; overflow-y: auto; padding: 0 8px 12px; }
.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s;
}
.session-item:hover { background: #f5f7fa; }
.session-item.active { background: #ecf5ff; }
.s-title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  color: #303133;
}
.s-actions { display: none; gap: 8px; }
.session-item:hover .s-actions { display: flex; }
.s-icon { color: #909399; }
.s-icon:hover { color: #409eff; }
</style>
