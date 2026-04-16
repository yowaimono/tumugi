<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ensureSeed, tasks } from '../../store/chief'

onMounted(() => ensureSeed())

const router = useRouter()

const list = computed(() => tasks.value)

const open = async (id: number) => {
  await router.push(`/tasks/${id}`)
}

const statusText = (s: string) => {
  if (s === 'pending') return '待接收'
  if (s === 'accepted') return '处理中'
  if (s === 'done') return '已完成'
  return s
}
</script>

<template>
  <div class="stack">
    <div class="card header">
      <div>
        <div class="title">巡河任务</div>
        <div class="desc">系统检测到疑似“四乱”后会给你下发任务</div>
      </div>
    </div>

    <div v-if="list.length === 0" class="card">
      <div class="empty">暂无任务</div>
    </div>

    <div v-for="t in list" :key="t.id" class="card item" @click="open(t.id)">
      <div class="row">
        <div class="left">
          <div class="item-title">{{ t.title || '巡河任务' }}</div>
          <div class="meta">{{ new Date(t.created_at).toLocaleString() }}</div>
          <div class="meta" v-if="t.lon && t.lat">位置：{{ t.lon }}, {{ t.lat }}</div>
        </div>
        <div class="right">
          <span class="pill" :class="t.status">{{ statusText(t.status) }}</span>
          <span class="chev">›</span>
        </div>
      </div>
    </div>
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

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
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

.item {
  cursor: pointer;
}

.row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.left {
  min-width: 0;
}

.item-title {
  font-weight: 900;
  color: #111827;
}

.meta {
  margin-top: 6px;
  color: #6b7280;
  font-size: 13px;
}

.right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pill {
  font-size: 12px;
  font-weight: 800;
  padding: 6px 10px;
  border-radius: 999px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  color: #374151;
  white-space: nowrap;
}

.pill.pending {
  background: rgba(149, 213, 200, 0.15);
  border-color: rgba(149, 213, 200, 0.3);
  color: #2A6F65;
}

.pill.accepted {
  background: rgba(245, 158, 11, 0.12);
  border-color: rgba(245, 158, 11, 0.22);
  color: #92400e;
}

.pill.done {
  background: rgba(22, 163, 74, 0.12);
  border-color: rgba(22, 163, 74, 0.22);
  color: #166534;
}

.chev {
  font-size: 20px;
  color: #9ca3af;
}

.empty {
  color: #9ca3af;
  text-align: center;
  padding: 24px 0;
}
</style>
