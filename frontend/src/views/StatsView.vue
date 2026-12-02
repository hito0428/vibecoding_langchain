<template>
  <div class="page">
    <h2>📊 系统概览</h2>

    <!-- 统计卡片 -->
    <div class="stat-cards">
      <div v-for="card in cards" :key="card.label" class="stat-card">
        <div class="stat-num">{{ card.value }}</div>
        <div class="stat-label">{{ card.label }}</div>
      </div>
    </div>

    <!-- 近 7 天问答趋势 -->
    <el-card shadow="never" class="block">
      <template #header>近 7 天问答趋势</template>
      <el-table :data="trend" size="small">
        <el-table-column prop="date" label="日期" width="150" />
        <el-table-column label="消息数">
          <template #default="{ row }">
            <el-progress
              :percentage="trendPercent(row.count)"
              :stroke-width="14"
              :format="() => String(row.count)"
              :color="'#409eff'"
            />
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 操作日志 -->
    <el-card shadow="never" class="block">
      <template #header>操作日志</template>
      <el-table :data="logs" size="small" stripe>
        <el-table-column prop="username" label="用户" width="120" />
        <el-table-column label="动作" width="130">
          <template #default="{ row }">{{ actionText(row.action) }}</template>
        </el-table-column>
        <el-table-column prop="detail" label="详情" min-width="220" show-overflow-tooltip />
        <el-table-column prop="ip" label="IP" width="130" />
        <el-table-column prop="created_at" label="时间" width="170" />
      </el-table>
      <el-pagination
        class="pager"
        layout="prev, pager, next, total"
        :total="logTotal"
        :page-size="20"
        :current-page="logPage"
        @current-change="loadLogs"
      />
    </el-card>
  </div>
</template>

<script setup>
// 系统概览页（仅管理员）：统计卡片 + 近 7 天趋势 + 操作日志
import { computed, onMounted, ref } from 'vue'
import { logsApi, statsOverviewApi } from '../api'

const overview = ref(null)
const logs = ref([])
const logTotal = ref(0)
const logPage = ref(1)

const cards = computed(() => {
  const o = overview.value || {}
  return [
    { label: '用户数', value: o.users ?? 0 },
    { label: '会话数', value: o.sessions ?? 0 },
    { label: '消息数', value: o.messages ?? 0 },
    { label: '文档数', value: o.documents ?? 0 },
    { label: '知识分块数', value: o.chunks ?? 0 },
    { label: '👍 点赞', value: o.feedback_up ?? 0 },
    { label: '👎 点踩', value: o.feedback_down ?? 0 }
  ]
})

const trend = computed(() => (overview.value ? overview.value.trend : []))

// 趋势条长度按当日最大值折算成百分比
function trendPercent(count) {
  const max = Math.max(1, ...trend.value.map((t) => t.count))
  return Math.round((count / max) * 100)
}

const actionTextMap = {
  login: '登录',
  register: '注册',
  upload: '上传文档',
  delete_document: '删除文档',
  delete_session: '删除会话',
  change_password: '修改密码',
  feedback: '反馈'
}
const actionText = (a) => actionTextMap[a] || a

async function loadLogs(page = 1) {
  logPage.value = page
  const data = await logsApi(page, 20)
  logs.value = data.items
  logTotal.value = data.total
}

onMounted(async () => {
  overview.value = await statsOverviewApi()
  loadLogs(1)
})
</script>

<style scoped>
.page { padding: 24px; }
.page h2 { margin-bottom: 16px; }
.stat-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}
.stat-card {
  background: #fff;
  border-radius: 10px;
  padding: 18px;
  text-align: center;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
}
.stat-num { font-size: 28px; font-weight: 700; color: #409eff; }
.stat-label { margin-top: 6px; font-size: 13px; color: #909399; }
.block { margin-bottom: 20px; }
.pager { margin-top: 14px; justify-content: flex-end; }
</style>
