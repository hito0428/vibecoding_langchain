<template>
  <div class="up-wrap">
    <el-progress v-if="doc.status === 'processing'" :percentage="doc.progress" :stroke-width="10" />
    <el-tag v-else-if="doc.status === 'ready'" type="success">已就绪</el-tag>
    <el-tooltip v-else :content="doc.error_msg || '处理失败'" placement="top">
      <el-tag type="danger">失败</el-tag>
    </el-tooltip>
  </div>
</template>

<script setup>
// 文档处理状态展示：处理中显示进度条（后台线程分阶段更新），
// 完成后显示"已就绪"，失败时鼠标悬停可看原因
defineProps({
  doc: { type: Object, required: true }
})
</script>

<style scoped>
.up-wrap { min-width: 120px; }
</style>
