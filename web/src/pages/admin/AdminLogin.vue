<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { http } from '../../api/http'
import { setToken } from '../../auth/session'

const username = ref('')
const password = ref('')
const loading = ref(false)

const router = useRouter()
const route = useRoute()

const submit = async () => {
  loading.value = true
  try {
    const resp = await http.post('/admin/auth/login', {
      username: username.value,
      password: password.value,
    })
    setToken(resp.data.access_token)
    const redirect = (route.query.redirect as string) || '/admin'
    await router.push(redirect)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="admin-login">
    <el-card class="card" shadow="always">
      <template #header>
        <div class="header">
          <div class="title">Tumugi 管理后台登录</div>
          <el-link type="primary" :underline="false" @click="$router.push('/admin/register')">注册</el-link>
        </div>
      </template>
      <el-form label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="username" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" autocomplete="current-password" show-password />
        </el-form-item>
        <el-button type="primary" :loading="loading" style="width: 100%" @click="submit">
          登录
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.admin-login {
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
</style>
