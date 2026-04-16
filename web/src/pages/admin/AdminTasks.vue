<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { http } from '../../api/http'

type TaskItem = {
  id: number
  kind: string
  status: string
  detail: string | null
  title: string | null
  category: string | null
  division_code: string | null
  division_name: string | null
  lon: number | null
  lat: number | null
  feedback: string | null
  completion_images: string[]
  assigned_to: number | null
  assigned_username: string | null
  deadline_at: string | null
  last_reminded_at: string | null
  remind_count: number
  overdue_state: string | null
  created_at: string
  updated_at: string
}

type TasksPageOut = {
  items: TaskItem[]
  total: number
  page: number
  page_size: number
}

type DetectionItem = {
  id: number
  task_id: number
  category: string
  lon: number
  lat: number
  confidence: number | null
  detector_backend: string | null
  detector_model: string | null
  review_status: string
  review_comment: string | null
  reviewed_by: number | null
  reviewed_at: string | null
  reviewed_category: string | null
  reviewed_lon: number | null
  reviewed_lat: number | null
  effective_category: string | null
  effective_lon: number | null
  effective_lat: number | null
  image_path: string | null
}

type DetectionBackendItem = {
  name: string
  title: string
  description: string
}

type AuditFinding = {
  code: string
  level: string
  message: string
  suggestion: string
}

type EvidenceRef = {
  ref_id: string
  kind: string
  title: string
  summary: string
  source: string | null
  url: string | null
  score?: number
}

type AgentReportOut = {
  report_id: number
  task_id: number
  report_path: string
  report_url: string
  template_name: string | null
  content_markdown: string
  highlighted_markdown: string | null
  audit_status: string | null
  audit_score: number | null
  audit_findings: AuditFinding[]
  evidence_refs: EvidenceRef[]
}

type CompareRun = {
  backend: string
  model: string
  detection_count: number
  avg_confidence: number | null
  category_counts: Record<string, number>
}

type CompareOut = {
  baseline: CompareRun
  candidate: CompareRun
  overlap_count: number
  overlap_ratio_baseline: number
  overlap_ratio_candidate: number
  match_radius_m: number
  conclusion: string
}

const backendFallback: DetectionBackendItem[] = [
  { name: 'mock', title: 'Mock Random Detector', description: '内置占位检测器' },
  { name: 'http_model', title: 'Remote HTTP Detector', description: '标准 HTTP 检测服务适配器' },
  { name: 'multimodal_llm', title: 'Multimodal LLM Adapter', description: '多模态视觉服务适配器' },
]

const loading = ref(false)
const error = ref('')
const list = ref<TaskItem[]>([])

const page = ref(1)
const pageSize = ref(50)
const total = ref(0)

const q = ref('')
const kind = ref<string | null>(null)
const status = ref<string | null>(null)

const backends = ref<DetectionBackendItem[]>(backendFallback)

const taskDrawerVisible = ref(false)
const activeTask = ref<TaskItem | null>(null)
const detectionsLoading = ref(false)
const detectionsError = ref('')
const detections = ref<DetectionItem[]>([])

const reviewDialogVisible = ref(false)
const reviewSubmitting = ref(false)
const reviewTarget = ref<DetectionItem | null>(null)
const reviewForm = ref({
  review_status: 'approved',
  review_comment: '',
  reviewed_category: '',
  reviewed_lon: '' as string | number,
  reviewed_lat: '' as string | number,
})

const deadlineDialogVisible = ref(false)
const deadlineSubmitting = ref(false)
const deadlineTarget = ref<TaskItem | null>(null)
const deadlineForm = ref('')

const reportDialogVisible = ref(false)
const reportLoadingTaskId = ref<number | null>(null)
const reportResult = ref<AgentReportOut | null>(null)
const reportTemplate = ref<'standard' | 'brief' | 'compliance'>('standard')

const compareDialogVisible = ref(false)
const compareTask = ref<TaskItem | null>(null)
const compareRunning = ref(false)
const compareResult = ref<CompareOut | null>(null)
const compareForm = ref({
  baseline_backend: 'mock',
  baseline_model: 'mock-random-v1',
  baseline_params_json: '{}',
  candidate_backend: 'local_yolo',
  candidate_model: 'best-pt-local',
  candidate_params_json: '{}',
  count: 5,
  match_radius_m: 150,
})

const tasksCount = computed(() => total.value)
const overdueSummary = computed(() => {
  const stats = { overdue: 0, dueSoon: 0, normal: 0, unset: 0 }
  for (const item of list.value) {
    if (item.overdue_state === 'overdue') stats.overdue += 1
    else if (item.deadline_at && item.overdue_state !== 'completed') {
      const diff = new Date(item.deadline_at).getTime() - Date.now()
      if (diff <= 24 * 3600 * 1000) stats.dueSoon += 1
      else stats.normal += 1
    } else stats.unset += 1
  }
  return stats
})
const reviewStats = computed(() => {
  const stats = { pending: 0, approved: 0, corrected: 0, rejected: 0 }
  for (const item of detections.value) {
    const key = (item.review_status || 'pending') as keyof typeof stats
    if (key in stats) stats[key] += 1
  }
  return stats
})

function fmtDate(value: string | null | undefined) {
  if (!value) return '-'
  return new Date(value).toLocaleString()
}

function toInputDateTime(value: string | null | undefined) {
  if (!value) return ''
  const date = new Date(value)
  const offset = date.getTimezoneOffset()
  const local = new Date(date.getTime() - offset * 60000)
  return local.toISOString().slice(0, 16)
}

function safeNumber(value: number | null | undefined, digits = 6) {
  if (value == null || Number.isNaN(Number(value))) return '-'
  return Number(value).toFixed(digits)
}

function reviewTagType(statusValue: string) {
  if (statusValue === 'approved') return 'success'
  if (statusValue === 'corrected') return 'warning'
  if (statusValue === 'rejected') return 'danger'
  return 'info'
}

function auditTagType(statusValue?: string | null) {
  if (statusValue === 'pass') return 'success'
  if (statusValue === 'warn') return 'warning'
  if (statusValue === 'fail') return 'danger'
  return 'info'
}

function auditFindingType(level: string) {
  if (level === 'pass') return 'success'
  if (level === 'warn') return 'warning'
  if (level === 'fail') return 'danger'
  return 'info'
}

function overdueTagType(state?: string | null) {
  if (state === 'overdue') return 'danger'
  if (state === 'completed') return 'success'
  if (state === 'unset') return 'info'
  return 'warning'
}

function overdueLabel(row: TaskItem) {
  if (row.overdue_state === 'overdue') return '已逾期'
  if (row.overdue_state === 'completed') return '已完成'
  if (!row.deadline_at) return '未设置'
  const diff = new Date(row.deadline_at).getTime() - Date.now()
  return diff <= 24 * 3600 * 1000 ? '24h 内到期' : '进行中'
}

function highlightedSegments(value?: string | null) {
  return String(value || '').split(/(\[引[^\]]+\])/g).filter(Boolean)
}

async function refresh() {
  loading.value = true
  error.value = ''
  try {
    const resp = await http.get('/admin/tasks/page', {
      params: {
        page: page.value,
        page_size: pageSize.value,
        q: q.value.trim() || undefined,
        kind: kind.value || undefined,
        status: status.value || undefined,
      },
    })
    const data = resp.data as TasksPageOut
    list.value = data.items || []
    total.value = Number(data.total || 0)
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '加载失败'
  } finally {
    loading.value = false
  }
}

async function loadBackends() {
  try {
    const resp = await http.get('/admin/detection/backends')
    const data = Array.isArray(resp.data) ? (resp.data as DetectionBackendItem[]) : []
    if (data.length) backends.value = data
  } catch {
    backends.value = backendFallback
  }
}

function doSearch() {
  page.value = 1
  void refresh()
}

function resetFilters() {
  q.value = ''
  kind.value = null
  status.value = null
  page.value = 1
  void refresh()
}

function onPageChange(p: number) {
  page.value = p
  void refresh()
}

function onPageSizeChange(s: number) {
  pageSize.value = s
  page.value = 1
  void refresh()
}

async function loadDetections(taskId: number) {
  detectionsLoading.value = true
  detectionsError.value = ''
  try {
    const resp = await http.get('/detections', { params: { task_id: taskId } })
    detections.value = Array.isArray(resp.data) ? (resp.data as DetectionItem[]) : []
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    detectionsError.value = typeof msg === 'string' && msg ? msg : '检测结果加载失败'
    detections.value = []
  } finally {
    detectionsLoading.value = false
  }
}

async function openTaskDrawer(task: TaskItem) {
  activeTask.value = task
  taskDrawerVisible.value = true
  await loadDetections(task.id)
}

function openReviewDialog(row: DetectionItem) {
  reviewTarget.value = row
  reviewForm.value = {
    review_status: row.review_status || 'approved',
    review_comment: row.review_comment || '',
    reviewed_category: row.reviewed_category || row.effective_category || row.category || '',
    reviewed_lon: row.reviewed_lon ?? row.effective_lon ?? row.lon,
    reviewed_lat: row.reviewed_lat ?? row.effective_lat ?? row.lat,
  }
  reviewDialogVisible.value = true
}

async function submitReview() {
  if (!reviewTarget.value) return
  reviewSubmitting.value = true
  try {
    const payload: Record<string, unknown> = {
      review_status: reviewForm.value.review_status,
      review_comment: reviewForm.value.review_comment || undefined,
    }
    if (reviewForm.value.review_status === 'corrected') {
      payload.reviewed_category = reviewForm.value.reviewed_category || undefined
      payload.reviewed_lon = reviewForm.value.reviewed_lon === '' ? undefined : Number(reviewForm.value.reviewed_lon)
      payload.reviewed_lat = reviewForm.value.reviewed_lat === '' ? undefined : Number(reviewForm.value.reviewed_lat)
    }
    await http.patch(`/admin/detections/${reviewTarget.value.id}/review`, payload)
    ElMessage.success('复核结果已保存')
    reviewDialogVisible.value = false
    if (activeTask.value) await loadDetections(activeTask.value.id)
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    ElMessage.error(typeof msg === 'string' && msg ? msg : '复核保存失败')
  } finally {
    reviewSubmitting.value = false
  }
}

function openDeadlineDialog(task: TaskItem) {
  deadlineTarget.value = task
  deadlineForm.value = toInputDateTime(task.deadline_at)
  deadlineDialogVisible.value = true
}

async function submitDeadline() {
  if (!deadlineTarget.value) return
  deadlineSubmitting.value = true
  try {
    await http.patch(`/admin/tasks/${deadlineTarget.value.id}`, {
      deadline_at: deadlineForm.value ? new Date(deadlineForm.value).toISOString() : null,
    })
    ElMessage.success('截止时间已更新')
    deadlineDialogVisible.value = false
    await refresh()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    ElMessage.error(typeof msg === 'string' && msg ? msg : '截止时间更新失败')
  } finally {
    deadlineSubmitting.value = false
  }
}

async function sendReminder(task: TaskItem) {
  try {
    await http.post(`/admin/tasks/${task.id}/remind`, {
      content: `任务 ${task.title || `#${task.id}`} 已进入${overdueLabel(task)}状态，请尽快处理并反馈。`,
    })
    ElMessage.success('催办通知已发送')
    await refresh()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    ElMessage.error(typeof msg === 'string' && msg ? msg : '催办失败')
  }
}

async function generateReport(task: TaskItem) {
  reportLoadingTaskId.value = task.id
  try {
    const resp = await http.post(`/tasks/${task.id}/agent-report`, {
      template_name: reportTemplate.value,
      highlight_citations: true,
    }, {
      timeout: 120000,
    })
    reportResult.value = resp.data as AgentReportOut
    reportDialogVisible.value = true
    ElMessage.success('报告已生成，已附带模板切换与引用高亮结果')
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    ElMessage.error(typeof msg === 'string' && msg ? msg : '报告生成失败')
  } finally {
    reportLoadingTaskId.value = null
  }
}

function openCompareDialog(task: TaskItem) {
  compareTask.value = task
  compareResult.value = null
  compareDialogVisible.value = true
}

async function runCompare() {
  if (!compareTask.value) return
  compareRunning.value = true
  try {
    const payload = {
      baseline_backend: compareForm.value.baseline_backend,
      baseline_model: compareForm.value.baseline_model || undefined,
      baseline_params: JSON.parse(compareForm.value.baseline_params_json || '{}'),
      candidate_backend: compareForm.value.candidate_backend,
      candidate_model: compareForm.value.candidate_model || undefined,
      candidate_params: JSON.parse(compareForm.value.candidate_params_json || '{}'),
      count: compareForm.value.count,
      match_radius_m: compareForm.value.match_radius_m,
    }
    const resp = await http.post(`/admin/tasks/${compareTask.value.id}/detect-compare`, payload)
    compareResult.value = resp.data as CompareOut
    ElMessage.success('A/B 对比完成')
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    ElMessage.error(typeof msg === 'string' && msg ? msg : 'A/B 对比失败，请检查 JSON 参数')
  } finally {
    compareRunning.value = false
  }
}

onMounted(() => {
  void refresh()
  void loadBackends()
})
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">任务治理台</div>
          <div class="sub">共 {{ tasksCount }} 个任务，支持超时预警、人工复核、证据引用高亮、模板化报告和 A/B 对比</div>
        </div>
        <div class="summary-tags">
          <el-tag type="danger">逾期 {{ overdueSummary.overdue }}</el-tag>
          <el-tag type="warning">24h 到期 {{ overdueSummary.dueSoon }}</el-tag>
          <el-tag type="info">未设截止 {{ overdueSummary.unset }}</el-tag>
        </div>
      </div>

      <div class="toolbar">
        <el-input v-model="q" placeholder="按标题/分类/负责人/区划搜索" style="width: 280px" clearable @keyup.enter="doSearch" />
        <el-select v-model="kind" placeholder="类型 kind" clearable style="width: 160px" @change="doSearch">
          <el-option value="scan" label="scan" />
          <el-option value="patrol" label="patrol" />
        </el-select>
        <el-select v-model="status" placeholder="状态 status" clearable style="width: 160px" @change="doSearch">
          <el-option value="pending" label="pending" />
          <el-option value="accepted" label="accepted" />
          <el-option value="done" label="done" />
          <el-option value="running" label="running" />
          <el-option value="succeeded" label="succeeded" />
          <el-option value="failed" label="failed" />
        </el-select>
        <el-select v-model="reportTemplate" style="width: 180px">
          <el-option label="标准模板" value="standard" />
          <el-option label="简版纪要" value="brief" />
          <el-option label="合规模板" value="compliance" />
        </el-select>
        <el-button @click="doSearch">查询</el-button>
        <el-button plain @click="resetFilters">重置</el-button>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-table :data="list" v-loading="loading" border style="width: 100%" row-key="id">
      <el-table-column prop="id" label="ID" width="90" />
      <el-table-column prop="kind" label="kind" width="110" />
      <el-table-column prop="status" label="status" width="120" />
      <el-table-column prop="title" label="标题" min-width="220" />
      <el-table-column prop="category" label="分类" width="140" />
      <el-table-column label="行政区划" min-width="220">
        <template #default="{ row }">
          <span v-if="row.division_name">{{ row.division_name }}</span>
          <span v-else class="muted">未解析</span>
          <span v-if="row.division_code" class="muted">（{{ row.division_code }}）</span>
        </template>
      </el-table-column>
      <el-table-column label="负责人" width="160">
        <template #default="{ row }">
          <span v-if="row.assigned_username">{{ row.assigned_username }}</span>
          <span v-else class="muted">未分配</span>
        </template>
      </el-table-column>
      <el-table-column label="超时状态" width="130">
        <template #default="{ row }">
          <el-tag :type="overdueTagType(row.overdue_state)">{{ overdueLabel(row) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="截止时间" min-width="170">
        <template #default="{ row }">{{ fmtDate(row.deadline_at) }}</template>
      </el-table-column>
      <el-table-column label="催办" width="120">
        <template #default="{ row }">
          <div>{{ row.remind_count || 0 }} 次</div>
          <div class="muted">{{ fmtDate(row.last_reminded_at) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="360" fixed="right">
        <template #default="{ row }">
          <div class="ops">
            <el-button link type="primary" @click="openTaskDrawer(row)">检测/复核</el-button>
            <el-button link type="success" :loading="reportLoadingTaskId === row.id" @click="generateReport(row)">生成报告</el-button>
            <el-button link type="warning" @click="sendReminder(row)">催办</el-button>
            <el-button link @click="openDeadlineDialog(row)">截止时间</el-button>
            <el-button link type="info" @click="openCompareDialog(row)">A/B 对比</el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <div class="pager">
      <el-pagination
        background
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[20, 50, 100, 200]"
        @current-change="onPageChange"
        @size-change="onPageSizeChange"
      />
    </div>
  </el-card>

  <el-drawer v-model="taskDrawerVisible" size="74%" :title="activeTask ? `任务 #${activeTask.id} 检测治理与复核` : '检测治理'">
    <div v-if="activeTask" class="drawer-top">
      <div class="sub">{{ activeTask.title || '未命名任务' }}</div>
      <div class="stat-row">
        <el-tag :type="overdueTagType(activeTask.overdue_state)">{{ overdueLabel(activeTask) }}</el-tag>
        <el-tag type="info">待复核 {{ reviewStats.pending }}</el-tag>
        <el-tag type="success">通过 {{ reviewStats.approved }}</el-tag>
        <el-tag type="warning">修正 {{ reviewStats.corrected }}</el-tag>
        <el-tag type="danger">驳回 {{ reviewStats.rejected }}</el-tag>
      </div>
    </div>
    <el-alert v-if="detectionsError" :title="detectionsError" type="error" :closable="false" show-icon style="margin-bottom: 12px" />
    <el-table :data="detections" v-loading="detectionsLoading" border style="width: 100%" row-key="id">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column label="原始/有效类别" min-width="180">
        <template #default="{ row }">
          <div>{{ row.category }}</div>
          <div class="muted">有效：{{ row.effective_category || row.category }}</div>
        </template>
      </el-table-column>
      <el-table-column label="原始/有效坐标" min-width="220">
        <template #default="{ row }">
          <div>{{ safeNumber(row.lon) }}, {{ safeNumber(row.lat) }}</div>
          <div class="muted">有效：{{ safeNumber(row.effective_lon ?? row.lon) }}, {{ safeNumber(row.effective_lat ?? row.lat) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="模型" min-width="180">
        <template #default="{ row }">{{ row.detector_backend || '-' }} / {{ row.detector_model || '-' }}</template>
      </el-table-column>
      <el-table-column prop="confidence" label="置信度" width="110" />
      <el-table-column label="复核状态" width="120">
        <template #default="{ row }">
          <el-tag :type="reviewTagType(row.review_status)">{{ row.review_status || 'pending' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="证据" width="120">
        <template #default="{ row }">
          <a v-if="row.image_path" :href="`/static/${row.image_path}`" target="_blank">打开</a>
          <span v-else class="muted">-</span>
        </template>
      </el-table-column>
      <el-table-column label="备注" min-width="180">
        <template #default="{ row }">{{ row.review_comment || '-' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openReviewDialog(row)">复核</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-drawer>

  <el-dialog v-model="reviewDialogVisible" title="人工复核" width="560px">
    <el-form label-width="110px">
      <el-form-item label="复核状态">
        <el-select v-model="reviewForm.review_status" style="width: 100%">
          <el-option label="approved" value="approved" />
          <el-option label="corrected" value="corrected" />
          <el-option label="rejected" value="rejected" />
          <el-option label="pending" value="pending" />
        </el-select>
      </el-form-item>
      <template v-if="reviewForm.review_status === 'corrected'">
        <el-form-item label="修正类别">
          <el-input v-model="reviewForm.reviewed_category" placeholder="例如：乱堆 / 乱建" />
        </el-form-item>
        <el-form-item label="修正经度">
          <el-input v-model="reviewForm.reviewed_lon" placeholder="修正后的 lon" />
        </el-form-item>
        <el-form-item label="修正纬度">
          <el-input v-model="reviewForm.reviewed_lat" placeholder="修正后的 lat" />
        </el-form-item>
      </template>
      <el-form-item label="复核说明">
        <el-input v-model="reviewForm.review_comment" type="textarea" :rows="4" placeholder="填写通过、驳回或修正原因" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="reviewDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="reviewSubmitting" @click="submitReview">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="deadlineDialogVisible" title="设置截止时间" width="460px">
    <el-form label-width="90px">
      <el-form-item label="截止时间">
        <el-input v-model="deadlineForm" type="datetime-local" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="deadlineDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="deadlineSubmitting" @click="submitDeadline">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="reportDialogVisible" title="报告生成结果" width="1180px">
    <template v-if="reportResult">
      <div class="report-top">
        <el-tag type="success">模板 {{ reportResult.template_name || 'standard' }}</el-tag>
        <el-tag :type="auditTagType(reportResult.audit_status)">审校状态 {{ reportResult.audit_status || 'unknown' }}</el-tag>
        <el-tag type="info">审校分数 {{ reportResult.audit_score ?? '-' }}</el-tag>
        <el-tag type="warning">证据卡片 {{ reportResult.evidence_refs?.length || 0 }}</el-tag>
        <a :href="reportResult.report_url" target="_blank">打开报告文件</a>
      </div>

      <el-row :gutter="16">
        <el-col :span="9">
          <el-card shadow="never">
            <template #header>规则审校</template>
            <el-table :data="reportResult.audit_findings || []" border size="small" style="width: 100%">
              <el-table-column label="级别" width="90">
                <template #default="{ row }">
                  <el-tag :type="auditFindingType(row.level)">{{ row.level }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="message" label="说明" min-width="160" />
              <el-table-column prop="suggestion" label="建议" min-width="160" />
            </el-table>
          </el-card>
          <el-card shadow="never" style="margin-top: 12px">
            <template #header>证据引用卡片</template>
            <el-table :data="reportResult.evidence_refs || []" border size="small" style="width: 100%">
              <el-table-column prop="ref_id" label="引用ID" width="110" />
              <el-table-column prop="kind" label="类型" width="90" />
              <el-table-column prop="title" label="标题" min-width="180" />
              <el-table-column label="链接" width="90">
                <template #default="{ row }">
                  <a v-if="row.url" :href="row.url" target="_blank">打开</a>
                  <span v-else class="muted">-</span>
                </template>
              </el-table-column>
            </el-table>
          </el-card>
        </el-col>
        <el-col :span="15">
          <el-card shadow="never">
            <template #header>正文引用高亮</template>
            <div class="markdown-panel">
              <template v-for="(segment, index) in highlightedSegments(reportResult.highlighted_markdown || reportResult.content_markdown)" :key="index">
                <mark v-if="segment.startsWith('[引')" class="cite-mark">{{ segment }}</mark>
                <span v-else>{{ segment }}</span>
              </template>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </template>
  </el-dialog>

  <el-dialog v-model="compareDialogVisible" :title="compareTask ? `任务 #${compareTask.id} A/B 检测对比` : 'A/B 检测对比'" width="980px">
    <el-form label-width="120px">
      <el-row :gutter="16">
        <el-col :span="12">
          <el-form-item label="基线后端">
            <el-select v-model="compareForm.baseline_backend" style="width: 100%">
              <el-option v-for="item in backends" :key="item.name" :label="`${item.title} (${item.name})`" :value="item.name" />
            </el-select>
          </el-form-item>
          <el-form-item label="基线模型">
            <el-input v-model="compareForm.baseline_model" />
          </el-form-item>
          <el-form-item label="基线参数 JSON">
            <el-input v-model="compareForm.baseline_params_json" type="textarea" :rows="5" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="候选后端">
            <el-select v-model="compareForm.candidate_backend" style="width: 100%">
              <el-option v-for="item in backends" :key="item.name" :label="`${item.title} (${item.name})`" :value="item.name" />
            </el-select>
          </el-form-item>
          <el-form-item label="候选模型">
            <el-input v-model="compareForm.candidate_model" />
          </el-form-item>
          <el-form-item label="候选参数 JSON">
            <el-input v-model="compareForm.candidate_params_json" type="textarea" :rows="5" />
          </el-form-item>
        </el-col>
      </el-row>
      <el-row :gutter="16">
        <el-col :span="12">
          <el-form-item label="检测点数量">
            <el-input-number v-model="compareForm.count" :min="1" :max="50" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="匹配阈值(米)">
            <el-input-number v-model="compareForm.match_radius_m" :min="10" :max="5000" />
          </el-form-item>
        </el-col>
      </el-row>
    </el-form>

    <div class="compare-actions">
      <el-button type="primary" :loading="compareRunning" @click="runCompare">开始对比</el-button>
    </div>

    <template v-if="compareResult">
      <el-alert :title="compareResult.conclusion" type="info" :closable="false" show-icon style="margin-bottom: 12px" />
      <el-row :gutter="16">
        <el-col :span="12">
          <el-card shadow="never">
            <template #header>基线结果</template>
            <div class="kv">后端：{{ compareResult.baseline.backend }} / {{ compareResult.baseline.model }}</div>
            <div class="kv">点位数：{{ compareResult.baseline.detection_count }}</div>
            <div class="kv">平均置信度：{{ compareResult.baseline.avg_confidence ?? '-' }}</div>
            <div class="kv">分类统计：{{ compareResult.baseline.category_counts }}</div>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="never">
            <template #header>候选结果</template>
            <div class="kv">后端：{{ compareResult.candidate.backend }} / {{ compareResult.candidate.model }}</div>
            <div class="kv">点位数：{{ compareResult.candidate.detection_count }}</div>
            <div class="kv">平均置信度：{{ compareResult.candidate.avg_confidence ?? '-' }}</div>
            <div class="kv">分类统计：{{ compareResult.candidate.category_counts }}</div>
          </el-card>
        </el-col>
      </el-row>
      <div class="stat-row" style="margin-top: 12px">
        <el-tag type="success">重合点 {{ compareResult.overlap_count }}</el-tag>
        <el-tag type="info">基线重合率 {{ compareResult.overlap_ratio_baseline }}</el-tag>
        <el-tag type="info">候选重合率 {{ compareResult.overlap_ratio_candidate }}</el-tag>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.title {
  font-weight: 800;
}

.sub,
.muted {
  margin-top: 2px;
  font-size: 12px;
  color: #6b7280;
}

.summary-tags,
.toolbar,
.ops,
.pager,
.stat-row,
.report-top,
.compare-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
}

.toolbar {
  margin-top: 12px;
}

.pager {
  margin-top: 12px;
  justify-content: flex-end;
}

.drawer-top {
  margin-bottom: 12px;
}

.report-top,
.compare-actions {
  margin-bottom: 12px;
}

.kv {
  margin-bottom: 8px;
  font-size: 14px;
  color: #374151;
}

.markdown-panel {
  max-height: 620px;
  overflow: auto;
  padding: 14px;
  white-space: pre-wrap;
  line-height: 1.75;
  background: linear-gradient(180deg, #fffef5, #ffffff);
  border-radius: 14px;
  border: 1px solid #f1f5f9;
}

.cite-mark {
  padding: 0 6px;
  margin: 0 2px;
  border-radius: 8px;
  background: #ffe066;
  color: #7c2d12;
}
</style>
