<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { http } from '../../api/http'
import { setToken } from '../../auth/session'

const username = ref('')
const password = ref('')
const password2 = ref('')
const loading = ref(false)
const error = ref('')

const router = useRouter()
const route = useRoute()

const submit = async () => {
  error.value = ''
  if (!username.value.trim()) {
    error.value = '请输入用户名'
    return
  }
  if (password.value.length < 6) {
    error.value = '密码至少 6 位'
    return
  }
  if (password.value !== password2.value) {
    error.value = '两次输入的密码不一致'
    return
  }

  loading.value = true
  try {
    const resp = await http.post('/auth/register', {
      username: username.value,
      password: password.value,
      role: 'admin',
    })
    setToken(resp.data.access_token)
    const redirect = (route.query.redirect as string) || '/admin'
    await router.push(redirect)
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '注册失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="admin-register">
    <el-card class="card" shadow="always">
      <template #header>
        <div class="header">
          <div class="title">Tumugi 管理后台注册</div>
          <el-link type="primary" :underline="false" @click="$router.push('/admin/login')">去登录</el-link>
        </div>
      </template>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />

      <el-form label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="username" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" autocomplete="new-password" show-password />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="password2" type="password" autocomplete="new-password" show-password />
        </el-form-item>
        <el-button type="primary" :loading="loading" style="width: 100%" @click="submit">注册并登录</el-button>
      </el-form>

      <div class="hint">仅允许创建 1 个 admin 账号（若已存在会提示 Admin already exists）。</div>
    </el-card>
  </div>
</template>

<style scoped>
.admin-register {
  height: 100vh;
  width: 100vw;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f7fa;
  padding: 16px;
}

.card {
  width: 420px;
  max-width: 100%;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.title {
  font-weight: 800;
}

.hint {
  margin-top: 12px;
  font-size: 12px;
  color: #6b7280;
}
</style>
