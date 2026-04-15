<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { http } from '../../api/http'

type AnalyticsOut = {
  total_tasks: number
  overdue_tasks: number
  due_soon_tasks: number
  completed_today: number
  completion_rate: number
  avg_turnaround_hours: number | null
  status_counts: Record<string, number>
  kind_counts: Record<string, number>
  review_counts: Record<string, number>
  report_template_counts: Record<string, number>
  overdue_items: Array<Record<string, any>>
  pending_review_items: Array<Record<string, any>>
  reminder_items: Array<Record<string, any>>
}

const router = useRouter()
const health = ref<'ok' | 'bad' | 'loading'>('loading')
const loading = ref(false)
const analytics = ref<AnalyticsOut | null>(null)

const overviewCards = computed(() => {
  const data = analytics.value
  if (!data) return []
  return [
    { label: '任务总量', value: data.total_tasks, tone: 'teal' },
    { label: '已逾期', value: data.overdue_tasks, tone: 'red' },
    { label: '24h 到期', value: data.due_soon_tasks, tone: 'amber' },
    { label: '今日完成', value: data.completed_today, tone: 'green' },
    { label: '完成率', value: `${data.completion_rate}%`, tone: 'blue' },
    { label: '平均闭环时长', value: data.avg_turnaround_hours == null ? '-' : `${data.avg_turnaround_hours}h`, tone: 'slate' },
  ]
})

function fmtDate(value?: string | null) {
  if (!value) return '-'
  return new Date(value).toLocaleString()
}

async function loadAnalytics() {
  loading.value = true
  try {
    const [healthResp, analyticsResp] = await Promise.all([
      http.get('/health'),
      http.get('/admin/tasks/analytics'),
    ])
    health.value = healthResp.status === 200 ? 'ok' : 'bad'
    analytics.value = analyticsResp.data as AnalyticsOut
  } catch {
    health.value = 'bad'
  } finally {
    loading.value = false
  }
}

const go = async (path: string) => await router.push(path)

onMounted(() => {
  void loadAnalytics()
})
</script>

<template>
  <div class="dashboard">
    <section class="hero">
      <div>
        <div class="eyebrow">Tumugi Admin</div>
        <h1>任务治理与复核看板</h1>
        <p>把截止预警、人工复核、知识依据和报告模板串成一条可演示的业务链路。</p>
      </div>
      <div class="hero-actions">
        <el-tag v-if="health === 'loading'" type="info">系统状态检测中</el-tag>
        <el-tag v-else-if="health === 'ok'" type="success">系统健康</el-tag>
        <el-tag v-else type="danger">系统异常</el-tag>
        <el-button type="primary" @click="go('/admin/tasks')">进入任务治理台</el-button>
      </div>
    </section>

    <section class="grid stats" v-loading="loading">
      <article v-for="item in overviewCards" :key="item.label" class="metric-card" :data-tone="item.tone">
        <div class="metric-label">{{ item.label }}</div>
        <div class="metric-value">{{ item.value }}</div>
      </article>
    </section>

    <section class="grid panels" v-if="analytics">
      <el-card shadow="never" class="panel">
        <template #header>任务状态分布</template>
        <div class="chip-wrap">
          <el-tag v-for="(count, key) in analytics.status_counts" :key="key" type="info">{{ key }} {{ count }}</el-tag>
        </div>
      </el-card>

      <el-card shadow="never" class="panel">
        <template #header>检测复核分布</template>
        <div class="chip-wrap">
          <el-tag v-for="(count, key) in analytics.review_counts" :key="key" :type="key === 'pending' ? 'warning' : 'success'">
            {{ key }} {{ count }}
          </el-tag>
        </div>
      </el-card>

      <el-card shadow="never" class="panel">
        <template #header>报告模板使用情况</template>
        <div class="chip-wrap">
          <el-tag v-for="(count, key) in analytics.report_template_counts" :key="key" type="success">{{ key }} {{ count }}</el-tag>
        </div>
      </el-card>

      <el-card shadow="never" class="panel">
        <template #header>任务类型统计</template>
        <div class="chip-wrap">
          <el-tag v-for="(count, key) in analytics.kind_counts" :key="key">{{ key }} {{ count }}</el-tag>
        </div>
      </el-card>
    </section>

    <section class="grid tables" v-if="analytics">
      <el-card shadow="never" class="table-card">
        <template #header>逾期任务预警</template>
        <el-table :data="analytics.overdue_items" size="small" border>
          <el-table-column prop="id" label="ID" width="76" />
          <el-table-column prop="title" label="任务" min-width="180" />
          <el-table-column prop="status" label="状态" width="110" />
          <el-table-column label="截止时间" min-width="160">
            <template #default="{ row }">{{ fmtDate(row.deadline_at) }}</template>
          </el-table-column>
          <el-table-column prop="remind_count" label="催办" width="80" />
        </el-table>
      </el-card>

      <el-card shadow="never" class="table-card">
        <template #header>临期催办池</template>
        <el-table :data="analytics.reminder_items" size="small" border>
          <el-table-column prop="id" label="ID" width="76" />
          <el-table-column prop="title" label="任务" min-width="180" />
          <el-table-column label="截止时间" min-width="160">
            <template #default="{ row }">{{ fmtDate(row.deadline_at) }}</template>
          </el-table-column>
          <el-table-column label="上次催办" min-width="160">
            <template #default="{ row }">{{ fmtDate(row.last_reminded_at) }}</template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="table-card">
        <template #header>待人工复核</template>
        <el-table :data="analytics.pending_review_items" size="small" border>
          <el-table-column prop="id" label="检测ID" width="88" />
          <el-table-column prop="task_id" label="任务ID" width="88" />
          <el-table-column prop="category" label="类别" min-width="120" />
          <el-table-column prop="confidence" label="置信度" width="100" />
          <el-table-column label="创建时间" min-width="160">
            <template #default="{ row }">{{ fmtDate(row.created_at) }}</template>
          </el-table-column>
        </el-table>
      </el-card>
    </section>
  </div>
</template>

<style scoped>
.dashboard {
  display: grid;
  gap: 16px;
}

.hero {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  padding: 24px 28px;
  border-radius: 24px;
  background:
    radial-gradient(circle at top left, rgba(255, 255, 255, 0.6), transparent 36%),
    linear-gradient(135deg, #d8f3dc 0%, #b7e4c7 45%, #95d5b2 100%);
  box-shadow: 0 18px 48px rgba(20, 83, 45, 0.12);
}

.eyebrow {
  font-size: 12px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: #2d6a4f;
  font-weight: 700;
}

h1 {
  margin: 8px 0 10px;
  font-size: 30px;
  line-height: 1.15;
  color: #1b4332;
}

p {
  margin: 0;
  max-width: 680px;
  color: #2f3e46;
}

.hero-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: flex-end;
  justify-content: center;
}

.grid {
  display: grid;
  gap: 16px;
}

.stats {
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
}

.metric-card {
  padding: 18px 20px;
  border-radius: 20px;
  color: #102a43;
  background: #fff;
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
  border: 1px solid rgba(15, 23, 42, 0.06);
}

.metric-card[data-tone='red'] {
  background: linear-gradient(180deg, #fff5f5, #ffe3e3);
}

.metric-card[data-tone='amber'] {
  background: linear-gradient(180deg, #fff9db, #ffec99);
}

.metric-card[data-tone='green'] {
  background: linear-gradient(180deg, #ebfbee, #d3f9d8);
}

.metric-card[data-tone='blue'] {
  background: linear-gradient(180deg, #e7f5ff, #d0ebff);
}

.metric-card[data-tone='teal'] {
  background: linear-gradient(180deg, #e6fcf5, #c3fae8);
}

.metric-card[data-tone='slate'] {
  background: linear-gradient(180deg, #f8f9fa, #e9ecef);
}

.metric-label {
  font-size: 13px;
  color: #52606d;
}

.metric-value {
  margin-top: 10px;
  font-size: 28px;
  font-weight: 800;
}

.panels {
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
}

.tables {
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
}

.panel,
.table-card {
  border-radius: 20px;
}

.chip-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

@media (max-width: 900px) {
  .hero {
    flex-direction: column;
  }

  .hero-actions {
    align-items: flex-start;
  }
}
</style>
