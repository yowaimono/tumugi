<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { http, resolveAssetUrl } from '../../api/http'
import { useRouter } from 'vue-router'

type MeOut = {
  id: number
  username: string
  role: string
  administrator_id: number | null
  division_code?: string | null
  chief_level?: number | null
  avatar_url?: string | null
  created_at: string
}

type DivisionOut = {
  code: string
  name: string
  level: number
  parent_code: string | null
}

const me = ref<MeOut | null>(null)
const division = ref<DivisionOut | null>(null)
const loading = ref(false)
const router = useRouter()
const avatarUploading = ref(false)
const avatarError = ref('')
const avatarOk = ref('')
const avatarInput = ref<HTMLInputElement | null>(null)
const previewUrl = ref<string>('')

const initial = (name: string) => {
  const s = (name || '').trim()
  if (!s) return '河'
  return s.slice(0, 1).toUpperCase()
}

const pickAvatar = () => {
  avatarInput.value?.click()
}

const loadMe = async () => {
  loading.value = true
  try {
    const resp = await http.get('/auth/me')
    me.value = resp.data as MeOut
    division.value = null
    try {
      const d = await http.get('/chief/division')
      division.value = d.data as DivisionOut
    } catch {
      division.value = null
    }
  } catch {
    me.value = null
    division.value = null
  } finally {
    loading.value = false
  }
}

const onAvatarPicked = async (e: Event) => {
  avatarError.value = ''
  avatarOk.value = ''
  const input = e.target as HTMLInputElement
  const f = (input.files || [])[0]
  if (!f) return
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = URL.createObjectURL(f)

  avatarUploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', f)
    await http.post('/chief/avatar', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    avatarOk.value = '头像已更新'
    await loadMe()
  } catch (err: any) {
    const msg = err?.response?.data?.detail
    avatarError.value = typeof msg === 'string' && msg ? msg : '上传失败'
  } finally {
    avatarUploading.value = false
    if (avatarInput.value) avatarInput.value.value = ''
  }
}

onMounted(async () => {
  await loadMe()
})

onUnmounted(() => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
})

const go = async (path: string) => {
  await router.push(path)
}
</script>

<template>
  <div class="stack">
    <div class="card">
      <div class="title">我的</div>
      <div class="desc">账号信息</div>

      <div style="margin-top: 12px">
        <div class="avatar-row">
          <div class="avatar">
            <img v-if="me?.avatar_url" class="avatar-img" :src="resolveAssetUrl(me.avatar_url)" />
            <img v-else-if="previewUrl" class="avatar-img" :src="previewUrl" />
            <div v-else class="avatar-fallback">{{ initial(me?.username || '') }}</div>
          </div>
          <div class="avatar-meta">
            <div class="avatar-title">头像</div>
            <div class="avatar-sub">点击上传/更换</div>
          </div>
          <button class="avatar-btn" :disabled="avatarUploading" @click="pickAvatar">
            {{ avatarUploading ? '上传中…' : '上传' }}
          </button>
          <input
            ref="avatarInput"
            type="file"
            accept="image/*"
            class="file-input"
            @change="onAvatarPicked"
          />
        </div>
        <div v-if="avatarError" class="muted" style="margin-top: 8px; color: #b91c1c">{{ avatarError }}</div>
        <div v-if="avatarOk" class="muted" style="margin-top: 8px; color: #166534">{{ avatarOk }}</div>
      </div>

      <div v-if="loading" class="muted" style="margin-top: 10px">加载中…</div>

      <div v-else-if="!me" class="muted" style="margin-top: 10px">未加载</div>

      <div v-else class="kv" style="margin-top: 10px">
        <div class="row">
          <div class="k">用户ID</div>
          <div class="v">{{ me.id }}</div>
        </div>
        <div class="row">
          <div class="k">用户名</div>
          <div class="v">{{ me.username }}</div>
        </div>
        <div class="row">
          <div class="k">角色</div>
          <div class="v">
            <span class="pill">{{ me.role }}</span>
          </div>
        </div>
        <div class="row">
          <div class="k">行政区划</div>
          <div class="v">
            <span v-if="division" class="pill ok">{{ division.name }}（L{{ division.level }}）</span>
            <span v-else-if="me.division_code" class="pill warn">已设置（{{ me.division_code }}）</span>
            <span v-else class="pill warn">未设置</span>
          </div>
        </div>
        <div class="row">
          <div class="k">创建时间</div>
          <div class="v">{{ new Date(me.created_at).toLocaleString() }}</div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="title">工具</div>
      <div class="desc">反馈、版本、设置与缓存</div>

      <div class="menu" style="margin-top: 10px">
        <button class="menu-item" @click="go('/feedback')">
          <span class="mi-left">问题反馈</span>
          <span class="mi-right">›</span>
        </button>
        <button class="menu-item" @click="go('/settings')">
          <span class="mi-left">设置</span>
          <span class="mi-right">›</span>
        </button>
        <button class="menu-item" @click="go('/about')">
          <span class="mi-left">版本信息</span>
          <span class="mi-right">›</span>
        </button>
        <button class="menu-item danger" @click="go('/cache-clean')">
          <span class="mi-left">清理缓存</span>
          <span class="mi-right">›</span>
        </button>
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

.title {
  font-weight: 900;
  color: #111827;
}

.desc {
  margin-top: 6px;
  color: #6b7280;
  font-size: 13px;
}

.muted {
  color: #6b7280;
  font-size: 13px;
}

.avatar-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  border-radius: 14px;
  background: rgba(0, 0, 0, 0.01);
}

.avatar {
  width: 46px;
  height: 46px;
  border-radius: 16px;
  overflow: hidden;
  background: rgba(75, 175, 160, 0.12);
  border: 1px solid rgba(75, 175, 160, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
}

.avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar-fallback {
  font-weight: 900;
  color: #0f766e;
}

.avatar-meta {
  flex: 1;
}

.avatar-title {
  font-weight: 900;
  color: #111827;
  font-size: 13px;
}

.avatar-sub {
  margin-top: 4px;
  color: #6b7280;
  font-size: 12px;
}

.avatar-btn {
  border: 0;
  height: 34px;
  padding: 0 12px;
  border-radius: 12px;
  background: rgba(22, 163, 74, 0.12);
  color: #166534;
  font-weight: 900;
}

.avatar-btn:disabled {
  opacity: 0.55;
}

.file-input {
  display: none;
}

.kv {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.k {
  color: #6b7280;
  font-size: 13px;
}

.v {
  color: #111827;
  font-weight: 600;
  font-size: 13px;
  text-align: right;
  max-width: 70%;
  word-break: break-word;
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

.menu {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.menu-item {
  width: 100%;
  height: 44px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 12px;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #fff;
}

.menu-item:disabled {
  opacity: 0.55;
}

.mi-left {
  font-weight: 900;
  color: #111827;
  font-size: 13px;
}

.mi-right {
  color: #9ca3af;
  font-weight: 900;
}

.menu-item.danger {
  border-color: rgba(239, 68, 68, 0.18);
  background: rgba(239, 68, 68, 0.04);
}
</style>
