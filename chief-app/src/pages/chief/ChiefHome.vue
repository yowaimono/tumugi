<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ensureSeed, markNotificationRead, notifications, tasks, type ChiefNotification, type ChiefTask } from '../../store/chief'

const router = useRouter()

onMounted(() => ensureSeed())

const latestNotifs = computed(() => {
  const list = (notifications.value || []) as ChiefNotification[]
  return list.slice(0, 1)
})

const openNotif = async (id: number) => {
  await markNotificationRead(id)
  await router.push(`/notifications/${id}`)
}

function pad2(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}

function ymd(d: Date): string {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`
}

function dayStart(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate())
}

const month = ref<Date>(new Date())
const selected = ref<string>(ymd(new Date()))

const monthTitle = computed(() => `${month.value.getFullYear()}年${month.value.getMonth() + 1}月`)

const tasksByDay = computed(() => {
  const map = new Map<string, ChiefTask[]>()
  for (const t of (tasks.value || []) as ChiefTask[]) {
    const d = new Date(t.created_at)
    if (Number.isNaN(d.getTime())) continue
    const key = ymd(d)
    const arr = map.get(key) || []
    arr.push(t)
    map.set(key, arr)
  }
  for (const [k, arr] of map.entries()) {
    arr.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    map.set(k, arr)
  }
  return map
})

const selectedTasks = computed(() => tasksByDay.value.get(selected.value) || [])

const gridDays = computed(() => {
  const m = month.value
  const first = new Date(m.getFullYear(), m.getMonth(), 1)
  const last = new Date(m.getFullYear(), m.getMonth() + 1, 0)

  const firstWeekDay = (first.getDay() + 6) % 7
  const start = new Date(first)
  start.setDate(first.getDate() - firstWeekDay)

  const endWeekDay = (last.getDay() + 6) % 7
  const end = new Date(last)
  end.setDate(last.getDate() + (6 - endWeekDay))

  const out: { key: string; date: Date; inMonth: boolean; counts: { p: number; a: number; d: number } }[] = []
  let cur = dayStart(start)
  const endDay = dayStart(end)
  while (cur.getTime() <= endDay.getTime()) {
    const key = ymd(cur)
    const arr = tasksByDay.value.get(key) || []
    const counts = { p: 0, a: 0, d: 0 }
    for (const t of arr) {
      if (t.status === 'pending') counts.p += 1
      else if (t.status === 'accepted') counts.a += 1
      else if (t.status === 'done') counts.d += 1
    }
    out.push({
      key,
      date: new Date(cur),
      inMonth: cur.getMonth() === m.getMonth(),
      counts,
    })
    cur = new Date(cur.getFullYear(), cur.getMonth(), cur.getDate() + 1)
  }
  return out
})

const prevMonth = () => {
  month.value = new Date(month.value.getFullYear(), month.value.getMonth() - 1, 1)
}

const nextMonth = () => {
  month.value = new Date(month.value.getFullYear(), month.value.getMonth() + 1, 1)
}

const pickDay = (key: string) => {
  selected.value = key
}

const openTask = async (id: number) => {
  await router.push(`/tasks/${id}`)
}

const goAI = async () => {
  await router.push('/ai')
}
</script>

<template>
  <div class="stack">
    <section class="card">
      <div class="title">今日概览</div>
      <div class="desc">最新通知与巡检台账</div>
    </section>

    <section class="card">
      <div class="row" style="align-items: flex-end">
        <div>
          <div class="title">最新通知</div>
          <div class="desc">仅显示标题</div>
        </div>
        <button class="ghost" @click="$router.push('/notifications')">更多</button>
      </div>

      <div v-if="latestNotifs.length === 0" class="empty" style="padding: 10px 0">暂无通知</div>
      <div v-else class="list">
        <div v-for="n in latestNotifs" :key="n.id" class="notif" @click="openNotif(n.id)">
          <span class="dot" v-if="!n.read" />
          <span class="notif-title">{{ n.title }}</span>
          <span class="chev">›</span>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="row" style="align-items: flex-end">
        <div>
          <div class="title">巡检台账</div>
          <div class="desc">按天查看任务派发与处理状态</div>
        </div>
        <button class="ghost" @click="$router.push('/tasks')">全部任务</button>
      </div>

      <div class="cal-head">
        <button class="cal-nav" @click="prevMonth">‹</button>
        <div class="cal-title">{{ monthTitle }}</div>
        <button class="cal-nav" @click="nextMonth">›</button>
      </div>

      <div class="week">
        <div class="wk">一</div>
        <div class="wk">二</div>
        <div class="wk">三</div>
        <div class="wk">四</div>
        <div class="wk">五</div>
        <div class="wk">六</div>
        <div class="wk">日</div>
      </div>

      <div class="grid">
        <button
          v-for="cell in gridDays"
          :key="cell.key"
          class="day"
          :class="{ off: !cell.inMonth, active: cell.key === selected }"
          @click="pickDay(cell.key)"
        >
          <div class="dnum">{{ cell.date.getDate() }}</div>
          <div class="badges" v-if="cell.counts.p || cell.counts.a || cell.counts.d">
            <span v-if="cell.counts.p" class="b p">待{{ cell.counts.p }}</span>
            <span v-if="cell.counts.a" class="b a">中{{ cell.counts.a }}</span>
            <span v-if="cell.counts.d" class="b d">完{{ cell.counts.d }}</span>
          </div>
        </button>
      </div>

      <div class="ledger">
        <div class="ledger-title">{{ selected }}（{{ selectedTasks.length }}）</div>
        <div v-if="selectedTasks.length === 0" class="empty" style="padding: 10px 0">当天无任务</div>
        <div v-else class="task-list">
          <div v-for="t in selectedTasks.slice(0, 6)" :key="t.id" class="task" @click="openTask(t.id)">
            <div class="task-left">
              <div class="task-name">{{ t.title || '巡河任务' }}</div>
              <div class="task-meta">{{ new Date(t.created_at).toLocaleTimeString() }} · {{ t.category || '-' }}</div>
            </div>
            <div class="task-right">
              <span class="pill" :class="t.status">{{ t.status === 'pending' ? '待接收' : t.status === 'accepted' ? '处理中' : '已完成' }}</span>
              <span class="chev">›</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="card ai" @click="goAI">
      <div>
        <div class="title">巡检 AI</div>
        <div class="desc">AI 辅助研判入口（建设中）</div>
      </div>
      <div class="ai-right">›</div>
    </section>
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

.title {
  font-weight: 900;
  color: #111827;
}

.desc {
  margin-top: 6px;
  color: #6b7280;
  font-size: 13px;
}

.kv {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.ghost {
  border: 0;
  background: transparent;
  color: #2563eb;
  font-size: 13px;
  font-weight: 800;
  padding: 6px 0;
}

.list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.notif {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #fff;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #ef4444;
}

.notif-title {
  flex: 1;
  font-size: 13px;
  color: #111827;
  font-weight: 800;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chev {
  color: #9ca3af;
  font-weight: 900;
}

.cal-head {
  margin-top: 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.cal-nav {
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: #fff;
  border-radius: 12px;
  width: 40px;
  height: 36px;
  font-weight: 900;
  color: #111827;
}

.cal-title {
  font-weight: 900;
  color: #111827;
}

.week {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 6px;
}

.wk {
  text-align: center;
  font-size: 12px;
  color: #6b7280;
  font-weight: 800;
}

.grid {
  margin-top: 6px;
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 6px;
}

.day {
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #fff;
  border-radius: 12px;
  padding: 8px 6px;
  min-height: 56px;
  text-align: left;
}

.day.off {
  opacity: 0.45;
}

.day.active {
  border-color: rgba(75, 175, 160, 0.7);
  background: rgba(75, 175, 160, 0.12);
}

.dnum {
  font-weight: 900;
  color: #111827;
  font-size: 12px;
}

.badges {
  margin-top: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.b {
  font-size: 10px;
  font-weight: 900;
  padding: 2px 6px;
  border-radius: 999px;
  width: fit-content;
}

.b.p {
  background: rgba(245, 158, 11, 0.14);
  color: #92400e;
  border: 1px solid rgba(245, 158, 11, 0.25);
}

.b.a {
  background: rgba(59, 130, 246, 0.12);
  color: #1d4ed8;
  border: 1px solid rgba(59, 130, 246, 0.22);
}

.b.d {
  background: rgba(34, 197, 94, 0.12);
  color: #166534;
  border: 1px solid rgba(34, 197, 94, 0.22);
}

.ledger {
  margin-top: 12px;
  border-top: 1px dashed rgba(0, 0, 0, 0.08);
  padding-top: 12px;
}

.ledger-title {
  font-weight: 900;
  color: #111827;
  margin-bottom: 10px;
}

.task-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.task {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.task-name {
  font-size: 13px;
  font-weight: 900;
  color: #111827;
}

.task-meta {
  margin-top: 4px;
  font-size: 12px;
  color: #6b7280;
}

.task-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 900;
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.pill.pending {
  background: rgba(245, 158, 11, 0.14);
  border-color: rgba(245, 158, 11, 0.25);
  color: #92400e;
}

.pill.accepted {
  background: rgba(59, 130, 246, 0.12);
  border-color: rgba(59, 130, 246, 0.22);
  color: #1d4ed8;
}

.pill.done {
  background: rgba(34, 197, 94, 0.12);
  border-color: rgba(34, 197, 94, 0.22);
  color: #166534;
}

.ai {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  border: 1px solid rgba(75, 175, 160, 0.3);
  background: linear-gradient(180deg, rgba(75, 175, 160, 0.12), rgba(75, 175, 160, 0.05));
}

.ai-right {
  font-weight: 900;
  color: #0f766e;
}

.empty {
  color: #9ca3af;
  text-align: center;
}

.k {
  color: #6b7280;
  font-size: 13px;
}

.v {
  color: #111827;
  font-weight: 700;
  font-size: 13px;
  text-align: right;
  max-width: 70%;
  word-break: break-word;
}

.muted {
  color: #6b7280;
  font-size: 13px;
}

.pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  background: rgba(149, 213, 200, 0.16);
  color: #0f766e;
  border: 1px solid rgba(149, 213, 200, 0.35);
}

.pill.warn {
  background: rgba(245, 158, 11, 0.14);
  border-color: rgba(245, 158, 11, 0.35);
  color: #92400e;
}

.pill.ok {
  background: rgba(34, 197, 94, 0.12);
  border-color: rgba(34, 197, 94, 0.28);
  color: #166534;
}

.btn {
  margin-top: 2px;
  width: 100%;
  height: 42px;
  border-radius: 12px;
  border: 0;
  background: #4BAFA0;
  color: #fff;
  font-weight: 800;
}
</style>
