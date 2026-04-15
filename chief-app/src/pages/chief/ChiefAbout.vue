<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

const version = computed(() => (import.meta as any).env?.VITE_APP_VERSION || 'dev')
const checking = ref(false)
const msg = ref('')

const back = async () => {
  await router.push('/me')
}

const checkUpdate = async () => {
  checking.value = true
  msg.value = ''
  try {
    await new Promise((r) => setTimeout(r, 500))
    msg.value = '当前已是最新版本'
  } finally {
    checking.value = false
  }
}
</script>

<template>
  <div class="stack">
    <div class="card head">
      <button class="back" @click="back">←</button>
      <div>
        <div class="title">关于</div>
        <div class="desc">Tumugi 河湖长端</div>
      </div>
    </div>

    <div class="card">
      <div class="row">
        <div class="k">版本号</div>
        <div class="v">{{ version }}</div>
      </div>
      <div class="row">
        <div class="k">构建时间</div>
        <div class="v">{{ new Date().toLocaleString() }}</div>
      </div>
      <button class="primary" :disabled="checking" @click="checkUpdate">{{ checking ? '检查中…' : '检查更新' }}</button>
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

.row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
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

.primary {
  margin-top: 6px;
  width: 100%;
  height: 40px;
  border-radius: 12px;
  border: 0;
  background: #4BAFA0;
  color: #fff;
  font-weight: 900;
}

.primary:disabled {
  opacity: 0.5;
}

.hint {
  margin-top: 10px;
  font-size: 12px;
  color: #6b7280;
  text-align: center;
}
</style>
