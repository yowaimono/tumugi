<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { clearSession } from '../auth/session'

const route = useRoute()
const router = useRouter()

const active = computed(() => {
  const p = route.path
  if (p.startsWith('/admin/chiefs')) return '/admin/chiefs'
  if (p.startsWith('/admin/dispatch')) return '/admin/dispatch'
  if (p.startsWith('/admin/notifications')) return '/admin/notifications'
  if (p.startsWith('/admin/feedbacks')) return '/admin/feedbacks'
  if (p.startsWith('/admin/settings')) return '/admin/settings'
  return '/admin'
})

const logout = async () => {
  clearSession()
  await router.push('/admin/login')
}
</script>

<template>
  <el-container class="admin-layout">
    <el-aside width="220px" class="admin-aside">
      <div class="admin-brand">Tumugi 管理后台</div>
      <el-menu :default-active="active" class="admin-menu" router>
        <el-menu-item-group>
          <template #title>概览</template>
          <el-menu-item index="/admin">
            <el-icon><HomeFilled /></el-icon>
            <span>仪表盘</span>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group>
          <template #title>业务管理</template>
          <el-menu-item index="/admin/chiefs">
            <el-icon><User /></el-icon>
            <span>河湖长账号</span>
          </el-menu-item>
          <el-menu-item index="/admin/dispatch">
            <el-icon><Edit /></el-icon>
            <span>按区划派单</span>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group>
          <template #title>系统</template>
          <el-menu-item index="/admin/notifications">
            <el-icon><Bell /></el-icon>
            <span>通知发布</span>
          </el-menu-item>
          <el-menu-item index="/admin/feedbacks">
            <el-icon><ChatDotRound /></el-icon>
            <span>问题反馈</span>
          </el-menu-item>
          <el-menu-item index="/admin/settings">
            <el-icon><Setting /></el-icon>
            <span>系统设置</span>
          </el-menu-item>
        </el-menu-item-group>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="admin-header">
        <div class="admin-header-left">
          <span class="admin-title">后台管理</span>
        </div>
        <div class="admin-header-right">
          <el-button type="danger" plain @click="logout">退出登录</el-button>
        </div>
      </el-header>
      <el-main class="admin-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.admin-layout {
  height: 100vh;
  width: 100vw;
}

.admin-aside {
  background: linear-gradient(180deg, #0f766e 0%, #0b5d57 100%);
  color: #fff;
}

.admin-brand {
  height: 56px;
  display: flex;
  align-items: center;
  padding: 0 16px;
  font-weight: 700;
  letter-spacing: 0.5px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}

.admin-menu {
  border-right: none;
  background: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-hover-bg-color: rgba(255, 255, 255, 0.08);
  --el-menu-text-color: rgba(255, 255, 255, 0.88);
  --el-menu-active-color: #ffffff;
  --el-menu-active-bg-color: rgba(255, 255, 255, 0.12);
}

:deep(.el-menu-item-group__title) {
  color: rgba(255, 255, 255, 0.6);
  font-size: 12px;
  padding: 10px 16px 6px;
}

:deep(.el-menu-item) {
  margin: 4px 10px;
  border-radius: 10px;
}

.admin-header {
  background: #fff;
  border-bottom: 1px solid #e6e6e6;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
}

.admin-title {
  font-weight: 700;
  color: #303133;
}

.admin-main {
  background: #f6f7fb;
  padding: 16px;
}
</style>
