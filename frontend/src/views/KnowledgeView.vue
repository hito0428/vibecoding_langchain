<template>
  <div class="page">
    <div class="page-head">
      <h2>📚 知识库管理</h2>
      <div class="head-btns">
        <el-upload :show-file-list="false" :http-request="doUpload" :disabled="uploading">
          <el-button type="primary" :loading="uploading">上传文档</el-button>
        </el-upload>
        <el-button type="success" plain @click="urlDialog = true">抓取网页</el-button>
      </div>
    </div>

    <el-alert
      class="tip"
      type="info"
      :closable="false"
      show-icon
      title="支持 PDF / Word / Excel / txt / Markdown / HTML 网页文件上传，也可以直接粘贴网址抓取网页入库；单个文件不超过 50MB，上传后自动解析、分块并建立检索索引（混合检索 + 重排序）。"
    />

    <el-table :data="docs" stripe class="doc-table">
      <el-table-column prop="filename" label="文件名" min-width="200" show-overflow-tooltip />
      <el-table-column prop="file_type" label="格式" width="70" />
      <el-table-column label="大小" width="90">
        <template #default="{ row }">{{ formatSize(row.file_size) }}</template>
      </el-table-column>
      <el-table-column label="来源" width="110">
        <template #default="{ row }">
          <el-link v-if="row.source_url" :href="row.source_url" target="_blank" type="primary">
            查看原文 ↗
          </el-link>
          <span v-else class="no-source">—</span>
        </template>
      </el-table-column>
      <el-table-column label="处理进度" width="170">
        <template #default="{ row }">
          <UploadProgress :doc="row" />
        </template>
      </el-table-column>
      <el-table-column prop="chunk_count" label="分块数" width="80" />
      <el-table-column prop="created_at" label="上传时间" width="170" />
      <el-table-column label="操作" width="80">
        <template #default="{ row }">
          <el-button size="small" type="danger" link @click="removeDoc(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 抓取网页弹窗 -->
    <el-dialog v-model="urlDialog" title="抓取网页入库" width="520px">
      <el-input
        v-model="urlInput"
        placeholder="粘贴网页链接，如 https://example.com/goods/123.html"
        clearable
        @keyup.enter="submitUrl"
      />
      <div class="url-tip">系统将下载该网页、提取正文并自动入库（引用片段会附上原文链接）。</div>
      <template #footer>
        <el-button @click="urlDialog = false">取消</el-button>
        <el-button type="primary" :loading="urlLoading" @click="submitUrl">开始抓取</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
// 知识库管理页（仅管理员）：上传（带进度条）、处理状态轮询、删除
import { onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  deleteDocumentApi,
  ingestUrlApi,
  listDocumentsApi,
  uploadDocumentApi
} from '../api'
import UploadProgress from '../components/UploadProgress.vue'

const docs = ref([])
const uploading = ref(false)
const urlDialog = ref(false)
const urlInput = ref('')
const urlLoading = ref(false)
let timer = null

async function submitUrl() {
  const url = (urlInput.value || '').trim()
  if (!/^https?:\/\//i.test(url)) {
    ElMessage.warning('链接需要以 http:// 或 https:// 开头')
    return
  }
  urlLoading.value = true
  try {
    const doc = await ingestUrlApi(url)
    docs.value.unshift(doc)
    urlDialog.value = false
    urlInput.value = ''
    ElMessage.success('已提交抓取，正在后台解析入库…')
  } catch (e) {
    // 错误提示由拦截器统一处理
  } finally {
    urlLoading.value = false
  }
}

async function load() {
  docs.value = await listDocumentsApi()
}

async function doUpload({ file }) {
  uploading.value = true
  try {
    const doc = await uploadDocumentApi(file, () => {})
    docs.value.unshift(doc)
    ElMessage.success('已上传，正在后台解析入库…')
  } catch (e) {
    // 错误提示由拦截器统一处理
  } finally {
    uploading.value = false
  }
}

function startPolling() {
  // 有文档在处理中时每 1.5 秒刷新一次进度（后台线程分阶段更新进度到数据库）
  timer = setInterval(() => {
    if (docs.value.some((d) => d.status === 'processing')) load()
  }, 1500)
}

function removeDoc(row) {
  ElMessageBox.confirm(
    `确定删除「${row.filename}」吗？其全部检索内容（向量 + 关键词索引）将同步清除。`,
    '删除确认',
    { type: 'warning' }
  )
    .then(async () => {
      await deleteDocumentApi(row.id)
      docs.value = docs.value.filter((d) => d.id !== row.id)
      ElMessage.success('已删除')
    })
    .catch(() => {})
}

function formatSize(bytes) {
  if (bytes >= 1048576) return (bytes / 1048576).toFixed(1) + ' MB'
  if (bytes >= 1024) return (bytes / 1024).toFixed(0) + ' KB'
  return bytes + ' B'
}

onMounted(() => {
  load()
  startPolling()
})
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.page { padding: 24px; }
.page-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.head-btns { display: flex; gap: 10px; }
.tip { margin-bottom: 16px; }
.doc-table { background: #fff; }
.no-source { color: #c0c4cc; }
.url-tip { margin-top: 10px; font-size: 12px; color: #909399; }
</style>
