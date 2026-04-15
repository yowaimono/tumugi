<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { clearSession } from '../auth/session'
import { ensureSeed, resetChiefStore, unreadCount } from '../store/chief'

onMounted(() => ensureSeed())

const route = useRoute()
const router = useRouter()

const hideHeader = computed(() => Boolean(route.meta?.hideHeader))
const hideTabbar = computed(() => Boolean(route.meta?.hideTabbar))
const noMainPadding = computed(() => Boolean(route.meta?.noMainPadding))

const activeTab = computed(() => {
  const p = route.path
  if (p.startsWith('/notifications')) return 'notifications'
  if (p.startsWith('/tasks')) return 'tasks'
  if (p.startsWith('/me')) return 'me'
  return 'home'
})

const go = async (name: 'home' | 'notifications' | 'tasks' | 'me') => {
  if (name === 'home') await router.push('/')
  if (name === 'notifications') await router.push('/notifications')
  if (name === 'tasks') await router.push('/tasks')
  if (name === 'me') await router.push('/me')
}

const logout = async () => {
  clearSession()
  resetChiefStore()
  await router.push('/login')
}
</script>

<template>
  <div class="chief-shell">
    <header v-if="!hideHeader" class="chief-header">
      <div class="chief-header-title">Tumugi 河湖长</div>
      <button class="chief-header-action" @click="logout">退出</button>
    </header>

    <main class="chief-main" :class="{ nopad: noMainPadding }">
      <router-view />
    </main>

    <nav v-if="!hideTabbar" class="chief-tabbar" aria-label="tabbar">
      <button class="tab" :class="{ active: activeTab === 'home' }" @click="go('home')">
        <span class="tab-icon">🏠</span>
        <span class="tab-text">首页</span>
      </button>
      <button class="tab" :class="{ active: activeTab === 'notifications' }" @click="go('notifications')">
        <span class="tab-icon">
          🔔
          <span v-if="unreadCount" class="badge">{{ unreadCount > 99 ? '99+' : unreadCount }}</span>
        </span>
        <span class="tab-text">通知</span>
      </button>
      <button class="tab" :class="{ active: activeTab === 'tasks' }" @click="go('tasks')">
        <span class="tab-icon">🧾</span>
        <span class="tab-text">任务</span>
      </button>
      <button class="tab" :class="{ active: activeTab === 'me' }" @click="go('me')">
        <span class="tab-icon">👤</span>
        <span class="tab-text">我的</span>
      </button>
    </nav>
  </div>
</template>

<style scoped>
.chief-shell {
  height: 100vh;
  width: 100vw;
  display: flex;
  flex-direction: column;
  background: #f6f7fb;
}

.chief-header {
  height: 52px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 12px;
  background: #ffffff;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}

.chief-header-title {
  font-weight: 700;
  font-size: 16px;
  color: #111827;
}

.chief-header-action {
  appearance: none;
  border: 0;
  background: transparent;
  color: #4BAFA0;
  font-weight: 600;
  padding: 8px 10px;
}

.chief-main {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 12px;
}

.chief-main.nopad {
  padding: 0;
  overflow: hidden;
}

.chief-tabbar {
  height: 58px;
  display: flex;
  background: #ffffff;
  border-top: 1px solid rgba(0, 0, 0, 0.06);
}

.tab {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  border: 0;
  background: transparent;
  padding: 6px 0;
}

.tab-icon {
  font-size: 18px;
  line-height: 1;
  position: relative;
}

.badge {
  position: absolute;
  top: -7px;
  right: -12px;
  min-width: 18px;
  height: 18px;
  border-radius: 999px;
  background: #ef4444;
  color: #fff;
  font-size: 10px;
  line-height: 18px;
  text-align: center;
  padding: 0 5px;
  transform: scale(0.95);
}

.tab-text {
  font-size: 12px;
  color: #6b7280;
}

.tab.active .tab-text {
  color: #3D9A8C;
  font-weight: 700;
}

@media (min-width: 768px) {
  .chief-shell {
    max-width: 420px;
    margin: 0 auto;
    border-left: 1px solid rgba(0, 0, 0, 0.06);
    border-right: 1px solid rgba(0, 0, 0, 0.06);
  }
}
</style>
