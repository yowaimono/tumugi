<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { fetchNotifications, fetchTasks, notifications, tasks } from '../../store/chief'

const router = useRouter()

const clearing = ref(false)
const msg = ref('')

const back = async () => {
  await router.push('/me')
}

const doClear = async () => {
  clearing.value = true
  msg.value = ''
  try {
    localStorage.removeItem('tumugi_nav_provider')

    tasks.value = []
    notifications.value = []
    await Promise.all([fetchTasks(), fetchNotifications()])

    msg.value = '已清理并刷新数据'
  } finally {
    clearing.value = false
  }
}
</script>

<template>
  <div class="stack">
    <div class="card head">
      <button class="back" @click="back">←</button>
      <div>
        <div class="title">清理缓存</div>
        <div class="desc">清理本地偏好并刷新任务/通知</div>
      </div>
    </div>

    <div class="card">
      <div class="section-title">会清理什么</div>
      <div class="item">导航偏好（高德/百度/腾讯）</div>
      <div class="item">本地临时数据（任务/通知将重新拉取）</div>
    </div>

    <div class="card">
      <button class="danger" :disabled="clearing" @click="doClear">{{ clearing ? '清理中…' : '确认清理并刷新' }}</button>
      <div v-if="msg" class="hint">{{ msg }}</div>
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

.section-title {
  font-weight: 900;
  color: #111827;
  margin-bottom: 10px;
}

.item {
  color: #374151;
  font-size: 13px;
  line-height: 1.6;
  padding: 8px 0;
  border-bottom: 1px dashed rgba(0, 0, 0, 0.08);
}

.item:last-child {
  border-bottom: 0;
}

.danger {
  width: 100%;
  height: 42px;
  border-radius: 12px;
  border: 0;
  background: #ef4444;
  color: #fff;
  font-weight: 900;
}

.danger:disabled {
  opacity: 0.5;
}

.hint {
  margin-top: 10px;
  font-size: 12px;
  color: #6b7280;
  text-align: center;
}
</style>
