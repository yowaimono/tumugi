<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { http } from '../../api/http'

const router = useRouter()

const content = ref('')
const sending = ref(false)
const error = ref('')
const ok = ref('')

const files = ref<File[]>([])
const previewUrls = ref<string[]>([])
const fileInput = ref<HTMLInputElement | null>(null)

const back = async () => {
  await router.push('/me')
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

const submit = async () => {
  error.value = ''
  ok.value = ''

  if (!content.value.trim()) {
    error.value = '请填写反馈内容'
    return
  }

  sending.value = true
  try {
    const fd = new FormData()
    fd.append('content', content.value.trim())
    for (const f of files.value.slice(0, 20)) {
      fd.append('files', f)
    }

    await http.post('/chief/feedback', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    ok.value = '已提交，感谢反馈！'
    content.value = ''
    setFiles([])
    if (fileInput.value) fileInput.value.value = ''
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '提交失败'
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
    <div class="card head">
      <button class="back" @click="back">←</button>
      <div>
        <div class="title">问题反馈</div>
        <div class="desc">反馈会同步给管理员处理</div>
      </div>
    </div>

    <div v-if="error" class="card warn">{{ error }}</div>
    <div v-if="ok" class="card ok">{{ ok }}</div>

    <div class="card">
      <div class="field">
        <label>反馈内容</label>
        <textarea v-model="content" rows="6" placeholder="例如：任务定位不准确、图片上传失败、希望增加…" />
      </div>

      <div class="field" style="margin-top: 12px">
        <label>图片（可选）</label>
        <input ref="fileInput" class="file-input" type="file" accept="image/*" multiple @change="onFilesPicked" />
        <div class="upload-row">
          <button class="pick-btn" type="button" @click="pickFiles">选择图片</button>
          <div class="hint">已选择 {{ files.length }} 张</div>
        </div>
        <div v-if="files.length" class="thumbs">
          <div v-for="(u, i) in previewUrls" :key="u" class="thumb">
            <img :src="u" class="thumb-img" />
            <button class="rm" type="button" @click="removeFile(i)">×</button>
          </div>
        </div>
      </div>

      <button class="primary" :disabled="sending" @click="submit">{{ sending ? '提交中…' : '提交反馈' }}</button>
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

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

label {
  font-size: 12px;
  color: #6b7280;
}

textarea {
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

.pick-btn {
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: #fff;
  border-radius: 12px;
  height: 40px;
  padding: 0 14px;
  font-weight: 900;
  color: #111827;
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
  display: block;
}

.rm {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 22px;
  height: 22px;
  border-radius: 999px;
  border: 0;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  font-weight: 900;
  line-height: 22px;
  text-align: center;
}

.primary {
  margin-top: 14px;
  width: 100%;
  height: 42px;
  border-radius: 12px;
  border: 0;
  background: #4BAFA0;
  color: #fff;
  font-weight: 900;
}

.primary:disabled {
  opacity: 0.5;
}

.warn {
  background: rgba(245, 158, 11, 0.12);
  border-color: rgba(245, 158, 11, 0.22);
  color: #92400e;
  font-weight: 800;
}

.ok {
  background: rgba(34, 197, 94, 0.12);
  border-color: rgba(34, 197, 94, 0.22);
  color: #166534;
  font-weight: 800;
}
</style>
