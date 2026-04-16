<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { http } from '../../api/http'
import { ensureSeed, getTaskById, type ChiefTask } from '../../store/chief'

type NotificationOut = {
  id: number
  user_id: number
  type: string
  title: string
  content: string
  images: string[]
  task_id: number | null
  read: boolean
  created_at: string
}

type NotificationDetailOut = {
  notification: NotificationOut
  task: ChiefTask | null
}

onMounted(() => ensureSeed())

const route = useRoute()
const router = useRouter()

const id = computed(() => Number(route.params.id) || 0)

const loading = ref(false)
const error = ref('')
const data = ref<NotificationDetailOut | null>(null)

const notif = computed(() => data.value?.notification || null)
const task = computed(() => {
  const t = data.value?.task
  if (t) return t
  const taskId = data.value?.notification?.task_id
  if (taskId) return getTaskById(taskId) || null
  return null
})

const statusText = (s?: string) => {
  if (s === 'pending') return '待接收'
  if (s === 'accepted') return '处理中'
  if (s === 'done') return '已完成'
  return '-'
}

async function load() {
  if (!id.value) return
  loading.value = true
  error.value = ''
  try {
    const resp = await http.get(`/chief/notifications/${id.value}`)
    data.value = resp.data as NotificationDetailOut
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '加载失败'
    data.value = null
  } finally {
    loading.value = false
  }
}

const back = async () => {
  await router.push('/notifications')
}

const openTask = async () => {
  const taskId = notif.value?.task_id
  if (!taskId) return
  await router.push(`/tasks/${taskId}`)
}

const openMap = async () => {
  const t = task.value
  if (!t || !t.lon || !t.lat) return
  await router.push(`/tasks/${t.id}/map`)
}

onMounted(load)
</script>

<template>
  <div class="stack">
    <div class="card head">
      <button class="back" @click="back">←</button>
      <div class="head-main">
        <div class="title">通知详情</div>
        <div class="desc" v-if="notif">{{ new Date(notif.created_at).toLocaleString() }}</div>
      </div>
    </div>

    <div v-if="loading" class="card"><div class="empty">加载中…</div></div>
    <div v-else-if="error" class="card"><div class="empty">{{ error }}</div></div>

    <template v-else-if="notif">
      <div class="card">
        <div class="n-title">{{ notif.title }}</div>
        <div class="n-content">{{ notif.content || '（无内容）' }}</div>
      </div>

      <div class="card" v-if="notif.images && notif.images.length">
        <div class="section-title">图片</div>
        <div class="imgs">
          <img v-for="(u, i) in notif.images" :key="i" :src="u" class="img" />
        </div>
      </div>

      <div class="card" v-if="task">
        <div class="section-title">任务摘要</div>
        <div class="meta">违规类型：{{ task.category || '-' }}</div>
        <div class="meta" v-if="task.lon && task.lat">
          位置：
          <button class="map-link" @click="openMap">查看位置</button>
        </div>
        <div class="meta">状态：{{ statusText(task.status) }}</div>
        <div class="meta">下发时间：{{ new Date(task.created_at).toLocaleString() }}</div>

        <button class="primary" style="margin-top: 12px" @click="openTask">查看任务</button>
      </div>

      <div class="card" v-else>
        <div class="empty">该通知不关联任务</div>
      </div>
    </template>

    <div v-else class="card"><div class="empty">通知不存在</div></div>
  </div>
</template>

<style scoped>
.stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.card {
  background: #fff;
  border: 1px solid rgba(0, 0, 0, 0.06);
  border-radius: 14px;
  padding: 14px;
}

.head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.back {
  border: 0;
  background: #f3f4f6;
  border-radius: 12px;
  width: 40px;
  height: 40px;
  font-weight: 900;
}

.title {
  font-weight: 900;
  color: #111827;
}

.desc {
  margin-top: 4px;
  color: #6b7280;
  font-size: 13px;
}

.n-title {
  font-weight: 900;
  color: #111827;
}

.n-content {
  margin-top: 10px;
  color: #374151;
  font-size: 13px;
  line-height: 1.5;
  white-space: pre-wrap;
}

.section-title {
  font-weight: 900;
  color: #111827;
  margin-bottom: 10px;
}

.meta {
  margin-top: 6px;
  color: #6b7280;
  font-size: 13px;
}

.map-link {
  border: 0;
  padding: 0;
  margin-left: 6px;
  background: transparent;
  color: #2563eb;
  font-weight: 800;
  text-decoration: underline;
}

.imgs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.img {
  width: 100%;
  height: 160px;
  object-fit: cover;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #f3f4f6;
}

.primary {
  border: 0;
  background: #95d5c8;
  color: #fff;
  border-radius: 12px;
  height: 40px;
  width: 100%;
  font-weight: 900;
}

.empty {
  color: #9ca3af;
  text-align: center;
  padding: 12px 0;
}
</style>
