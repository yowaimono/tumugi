<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { http } from '../../api/http'
import {
  clearAllNotifications,
  ensureSeed,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  notifications,
} from '../../store/chief'

type MeOut = {
  id: number
  username: string
  role: string
  division_code?: string | null
  chief_level?: number | null
  created_at: string
}

const me = ref<MeOut | null>(null)

const canBroadcast = computed(() => {
  const scope = String(me.value?.division_code || '').trim()
  if (!scope) return false
  const lvl = me.value?.chief_level
  if (typeof lvl === 'number') return lvl < 5
  return scope.length < 12
})

const loadMe = async () => {
  try {
    const resp = await http.get('/auth/me')
    me.value = resp.data as MeOut
  } catch {
    me.value = null
  }
}

onMounted(async () => {
  await Promise.all([ensureSeed(), loadMe()])
})

const router = useRouter()

const items = computed(() => notifications.value)

const open = async (id: number) => {
  await markNotificationRead(id)
  await router.push(`/notifications/${id}`)
}

const broadcastOpen = ref(false)
const title = ref('')
const content = ref('')
const sending = ref(false)
const error = ref('')
const ok = ref('')

const files = ref<File[]>([])
const previewUrls = ref<string[]>([])
const fileInput = ref<HTMLInputElement | null>(null)

const openBroadcast = () => {
  if (!canBroadcast.value) {
    error.value = '当前账号无法下发通知'
    return
  }
  error.value = ''
  ok.value = ''
  title.value = ''
  content.value = ''
  setFiles([])
  if (fileInput.value) fileInput.value.value = ''
  broadcastOpen.value = true
}

const pickFiles = () => {
  fileInput.value?.click()
}

const setFiles = (list: File[]) => {
  for (const u of previewUrls.value) URL.revokeObjectURL(u)
  files.value = list
  previewUrls.value = list.map((f) => URL.createObjectURL(f))
}

const onFilesPicked = (e: Event) => {
  const input = e.target as HTMLInputElement
  const list = Array.from(input.files || [])
  setFiles(list)
}

const removeFile = (idx: number) => {
  const next = files.value.slice()
  next.splice(idx, 1)
  setFiles(next)
  if (fileInput.value) fileInput.value.value = ''
}

const submitBroadcast = async () => {
  error.value = ''
  ok.value = ''
  if (!title.value.trim()) {
    error.value = '请填写标题'
    return
  }
  sending.value = true
  try {
    const fd = new FormData()
    fd.append('title', title.value.trim())
    fd.append('content', content.value.trim())
    for (const f of files.value.slice(0, 20)) {
      fd.append('files', f)
    }
    await http.post('/chief/notifications/broadcast', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    ok.value = '已下发'
    broadcastOpen.value = false
    await fetchNotifications()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '下发失败'
  } finally {
    sending.value = false
  }
}

onUnmounted(() => {
  for (const u of previewUrls.value) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="stack">
    <div class="card header">
      <div>
        <div class="title">通知</div>
        <div class="desc">任务推送、系统提醒都会出现在这里</div>
      </div>
      <div class="actions">
        <button v-if="canBroadcast" class="ghost" @click="openBroadcast">下发通知</button>
        <button class="ghost" @click="markAllNotificationsRead">全部已读</button>
        <button class="ghost danger" @click="clearAllNotifications">全部清空</button>
      </div>
    </div>

    <div v-if="error" class="card warn">{{ error }}</div>
    <div v-if="ok" class="card ok">{{ ok }}</div>

    <div v-if="items.length === 0" class="card">
      <div class="empty">暂无通知</div>
    </div>

    <div
      v-for="n in items"
      :key="n.id"
      class="card item"
      :class="{ unread: !n.read }"
      @click="open(n.id)"
    >
      <div class="row">
        <div class="left">
          <div class="item-title">{{ n.title }}</div>
          <div class="item-content">{{ n.content }}</div>
          <div class="meta">{{ new Date(n.created_at).toLocaleString() }}</div>
        </div>
        <div class="right">
          <span v-if="!n.read" class="dot" />
          <span class="chev">›</span>
        </div>
      </div>
    </div>
  </div>

  <div v-if="broadcastOpen" class="modal-mask" @click.self="broadcastOpen = false">
    <div class="modal">
      <div class="modal-title">向下级下发通知</div>
      <div class="modal-desc">将通知发送到你管辖范围内的下级河湖长（按行政区划前缀匹配）</div>

      <div class="field" style="margin-top: 12px">
        <label>标题</label>
        <input v-model="title" class="input" placeholder="请输入标题" />
      </div>

      <div class="field" style="margin-top: 12px">
        <label>内容（可选）</label>
        <textarea v-model="content" class="textarea" rows="4" placeholder="请输入内容" />
      </div>

      <div class="field" style="margin-top: 12px">
        <label>图片（可选）</label>
        <input ref="fileInput" class="file-input" type="file" accept="image/*" multiple @change="onFilesPicked" />
        <div class="upload-row">
          <button class="ghost" type="button" @click="pickFiles">选择图片</button>
          <div class="hint">已选择 {{ files.length }} 张</div>
        </div>
        <div v-if="files.length" class="thumbs">
          <div v-for="(u, i) in previewUrls" :key="u" class="thumb">
            <img :src="u" class="thumb-img" />
            <button class="rm" type="button" @click="removeFile(i)">×</button>
          </div>
        </div>
      </div>

      <div class="modal-actions">
        <button class="ghost" :disabled="sending" @click="broadcastOpen = false">取消</button>
        <button class="primary" :disabled="sending" @click="submitBroadcast">{{ sending ? '下发中…' : '确认下发' }}</button>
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

.actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-end;
}

.ghost {
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: transparent;
  border-radius: 12px;
  height: 34px;
  padding: 0 10px;
  font-weight: 700;
  color: #374151;
}

.ghost.danger {
  border-color: rgba(239, 68, 68, 0.3);
  color: #b91c1c;
  background: rgba(239, 68, 68, 0.05);
}

.primary {
  border: 0;
  background: #2563eb;
  color: #fff;
  border-radius: 12px;
  height: 34px;
  padding: 0 12px;
  font-weight: 900;
}

.warn {
  border-color: rgba(239, 68, 68, 0.18);
  background: rgba(239, 68, 68, 0.05);
  color: #b91c1c;
}

.ok {
  border-color: rgba(34, 197, 94, 0.18);
  background: rgba(34, 197, 94, 0.06);
  color: #166534;
}

.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 18px;
  z-index: 50;
}

.modal {
  width: 100%;
  max-width: 520px;
  background: #fff;
  border-radius: 16px;
  padding: 14px;
  border: 1px solid rgba(0, 0, 0, 0.08);
}

.modal-title {
  font-weight: 900;
  color: #111827;
}

.modal-desc {
  margin-top: 6px;
  color: #6b7280;
  font-size: 12px;
  line-height: 1.5;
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

.input {
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 0 12px;
  height: 40px;
  outline: none;
}

.textarea {
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 10px 12px;
  outline: none;
  resize: none;
}

.file-input {
  display: none;
}

.upload-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.hint {
  font-size: 12px;
  color: #6b7280;
}

.thumbs {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.thumb {
  position: relative;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  overflow: hidden;
  background: #f3f4f6;
  height: 74px;
}

.thumb-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.rm {
  position: absolute;
  right: 6px;
  top: 6px;
  border: 0;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  width: 24px;
  height: 24px;
  border-radius: 999px;
  font-weight: 900;
}

.modal-actions {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.item {
  cursor: pointer;
}

.item.unread {
  border-color: rgba(149, 213, 200, 0.4);
  background: rgba(149, 213, 200, 0.08);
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

.item-content {
  margin-top: 6px;
  color: #374151;
  font-size: 13px;
  line-height: 1.35;
}

.meta {
  margin-top: 8px;
  color: #9ca3af;
  font-size: 12px;
}

.right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dot {
  width: 10px;
  height: 10px;
  border-radius: 999px;
  background: #ef4444;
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

@media (min-width: 768px) {
  .actions {
    flex-direction: row;
    align-items: center;
  }
}
</style>
