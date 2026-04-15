<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { http } from '../../api/http'
import { setToken } from '../../auth/session'

const username = ref('')
const password = ref('')
const password2 = ref('')
const loading = ref(false)
const errorMsg = ref('')

const router = useRouter()
const route = useRoute()

const submit = async () => {
  errorMsg.value = ''
  if (!username.value.trim()) {
    errorMsg.value = '请输入用户名'
    return
  }
  if (password.value.length < 6) {
    errorMsg.value = '密码至少 6 位'
    return
  }
  if (password.value !== password2.value) {
    errorMsg.value = '两次输入的密码不一致'
    return
  }

  loading.value = true
  try {
    const resp = await http.post('/auth/register', {
      username: username.value,
      password: password.value,
    })
    setToken(resp.data.access_token)
    const redirect = (route.query.redirect as string) || '/'
    await router.push(redirect)
  } catch (e: any) {
    errorMsg.value = e?.response?.data?.detail || '注册失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="card">
      <div class="brand">注册河湖长账号</div>
      <div class="subtitle">注册后可登录使用巡河任务与通知功能</div>

      <div v-if="errorMsg" class="error">{{ errorMsg }}</div>

      <div class="field">
        <label>用户名</label>
        <input v-model="username" autocomplete="username" inputmode="text" />
      </div>
      <div class="field">
        <label>密码</label>
        <input v-model="password" type="password" autocomplete="new-password" />
      </div>
      <div class="field">
        <label>确认密码</label>
        <input v-model="password2" type="password" autocomplete="new-password" />
      </div>

      <button class="primary" :disabled="loading" @click="submit">{{ loading ? '注册中...' : '注册并进入' }}</button>

      <div class="hint">
        已有账号？
        <span class="link" @click="$router.push('/login')">去登录</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: linear-gradient(180deg, #e6f7f4, #ffffff);
}

.card {
  width: 100%;
  max-width: 420px;
  background: #fff;
  border: 1px solid rgba(0, 0, 0, 0.06);
  border-radius: 16px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.brand {
  font-weight: 900;
  font-size: 20px;
  color: #111827;
}

.subtitle {
  font-size: 12px;
  color: #6b7280;
}

.error {
  background: #fee2e2;
  border: 1px solid #fecaca;
  color: #991b1b;
  padding: 10px 12px;
  border-radius: 12px;
  font-size: 13px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

label {
  font-size: 12px;
  color: #6b7280;
}

input {
  height: 44px;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 0 12px;
  outline: none;
}

.primary {
  height: 44px;
  border-radius: 12px;
  border: 0;
  background: #95D5C8;
  color: #fff;
  font-weight: 800;
}

.primary:disabled {
  opacity: 0.7;
}

.hint {
  font-size: 12px;
  color: #6b7280;
  text-align: center;
}

.link {
  color: #4BAFA0;
  font-weight: 700;
}
</style>
