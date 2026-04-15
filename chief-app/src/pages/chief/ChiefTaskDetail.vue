<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { acceptTask, completeTaskWithImages, ensureSeed, fetchTasks, tasks } from '../../store/chief'
import { http } from '../../api/http'

onMounted(() => ensureSeed())

const route = useRoute()
const router = useRouter()

const id = computed(() => Number(route.params.id) || 0)

const task = computed(() => tasks.value.find((t) => t.id === id.value))

const feedback = ref('')
const files = ref<File[]>([])
const previewUrls = ref<string[]>([])
const fileInput = ref<HTMLInputElement | null>(null)
const error = ref('')

type DivisionNode = {
  value: string
  label: string
  leaf?: boolean
}

const delegateOpen = ref(false)
const delegateQuery = ref('')
const delegateLoading = ref(false)
const delegateResults = ref<{ code: string; name: string; level: number; parent_code: string | null }[]>([])
const delegatePickedCode = ref('')
const delegating = ref(false)
const delegateError = ref('')

const statusText = computed(() => {
  const s = task.value?.status
  if (s === 'pending') return '待接收'
  if (s === 'accepted') return '处理中'
  if (s === 'done') return '已完成'
  return '未知'
})

const back = async () => {
  await router.push('/tasks')
}

const openMap = async () => {
  if (!task.value) return
  if (!task.value.lon || !task.value.lat) return
  await router.push(`/tasks/${task.value.id}/map`)
}

const onAccept = async () => {
  if (!task.value) return
  error.value = ''
  await acceptTask(task.value.id)
}

const onComplete = async () => {
  if (!task.value) return
  error.value = ''
  if (!files.value.length) {
    error.value = '请至少上传 1 张现场图片'
    return
  }
  await completeTaskWithImages(task.value.id, feedback.value, files.value)
}

const canAccept = computed(() => task.value?.status === 'pending')
const canComplete = computed(() => task.value?.status === 'accepted')

const canDelegate = computed(() => {
  const t = task.value
  if (!t) return false
  if (t.status === 'done') return false
  return true
})

const openDelegate = () => {
  delegateError.value = ''
  delegateQuery.value = ''
  delegateResults.value = []
  delegatePickedCode.value = ''
  delegateOpen.value = true
}

const searchVillages = async () => {
  delegateError.value = ''
  delegateLoading.value = true
  try {
    const resp = await http.get('/chief/villages', {
      params: {
        q: delegateQuery.value.trim() || undefined,
        limit: 50,
      },
    })
    delegateResults.value = (resp.data || []) as any
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    delegateError.value = typeof msg === 'string' && msg ? msg : '加载村级列表失败'
    delegateResults.value = []
  } finally {
    delegateLoading.value = false
  }
}

const doDelegate = async () => {
  if (!task.value) return
  delegateError.value = ''
  const code = delegatePickedCode.value
  if (!code) {
    delegateError.value = '请选择村级行政区划'
    return
  }
  delegating.value = true
  try {
    await http.post(`/chief/tasks/${task.value.id}/delegate`, { division_code: code })
    delegateOpen.value = false
    await fetchTasks()
    await router.push('/tasks')
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    delegateError.value = typeof msg === 'string' && msg ? msg : '委派失败'
  } finally {
    delegating.value = false
  }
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

onUnmounted(() => {
  for (const u of previewUrls.value) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="stack">
    <div class="card head">
      <button class="back" @click="back">←</button>
      <div class="head-main">
        <div class="title">任务详情</div>
        <div class="desc">状态：{{ statusText }}</div>
      </div>
    </div>

    <div v-if="!task" class="card">
      <div class="empty">任务不存在</div>
    </div>

    <template v-else>
      <div class="card">
        <div class="t-title">{{ task.title || '巡河任务' }}</div>
        <div class="meta">类别：{{ task.category || '-' }}</div>
        <div class="meta" v-if="task.lon && task.lat">
          位置：
          <button class="map-link" @click="openMap">查看位置</button>
        </div>
        <div class="meta">时间：{{ new Date(task.created_at).toLocaleString() }}</div>
      </div>

      <div class="card" v-if="task.status !== 'done'">
        <div class="section-title">处理</div>
        <div v-if="error" class="warn">{{ error }}</div>
        <div class="actions">
          <button class="primary" :disabled="!canAccept" @click="onAccept">接收任务</button>
          <button class="ghost" :disabled="!canDelegate" @click="openDelegate">委派下级</button>
        </div>

        <div class="field">
          <label>处理反馈（可选）</label>
          <textarea v-model="feedback" rows="4" placeholder="例如：已到现场核实，发现...，采取了..." />
        </div>

        <div class="field" style="margin-top: 12px">
          <label>现场图片（必填，可多选）</label>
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

        <button class="success" :disabled="!canComplete" @click="onComplete">提交并完成</button>
      </div>

      <div class="card" v-else>
        <div class="section-title">处理结果</div>
        <div class="meta">反馈：</div>
        <pre class="pre">{{ task.feedback || '无' }}</pre>

        <div v-if="task.completion_images && task.completion_images.length" class="meta" style="margin-top: 12px">
          现场图片：
          <div class="imgs">
            <img v-for="(u, i) in task.completion_images" :key="i" :src="u" class="img" />
          </div>
        </div>
      </div>
    </template>
  </div>

  <div v-if="delegateOpen" class="modal-mask" @click.self="delegateOpen = false">
    <div class="modal">
      <div class="modal-title">委派到村级河湖长</div>
      <div class="modal-desc">选择村级行政区划后，系统会找到该村对应的河湖长并重新派发任务</div>

      <div v-if="delegateError" class="warn" style="margin-top: 10px">{{ delegateError }}</div>

      <div class="field" style="margin-top: 12px">
        <label>村名搜索（在你的管辖范围内）</label>
        <div class="row" style="margin-top: 6px; gap: 10px">
          <input v-model="delegateQuery" class="input" placeholder="例如：xx村 / xx社区" />
          <button class="ghost" :disabled="delegateLoading" @click="searchVillages">{{ delegateLoading ? '加载中…' : '搜索' }}</button>
        </div>

        <div v-if="delegateResults.length" class="pick-list" style="margin-top: 10px">
          <button
            v-for="d in delegateResults"
            :key="d.code"
            class="pick"
            :class="{ active: delegatePickedCode === d.code }"
            @click="delegatePickedCode = d.code"
          >
            <span class="pick-name">{{ d.name }}</span>
            <span class="pick-code">{{ d.code }}</span>
          </button>
        </div>
      </div>

      <div class="modal-actions">
        <button class="ghost" :disabled="delegating" @click="delegateOpen = false">取消</button>
        <button class="primary" :disabled="delegating" @click="doDelegate">{{ delegating ? '委派中…' : '确认委派' }}</button>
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

.t-title {
  font-weight: 900;
  color: #111827;
}

.meta {
  margin-top: 6px;
  color: #6b7280;
  font-size: 13px;
}

.section-title {
  font-weight: 900;
  color: #111827;
  margin-bottom: 10px;
}

.actions {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.primary {
  border: 0;
  background: #2563eb;
  color: #fff;
  border-radius: 12px;
  height: 40px;
  padding: 0 14px;
  font-weight: 900;
}

.primary:disabled {
  opacity: 0.5;
}

.ghost {
  border: 1px solid rgba(0, 0, 0, 0.12);
 input {
  flex: 1;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 0 12px;
  height: 40px;
  outline: none;
}

.pick-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pick {
  border: 1px solid rgba(0, 0, 0, 0.08);
  background: #fff;
  border-radius: 12px;
  padding: 10px 12px;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  text-align: left;
}

.pick.active {
  border-color: rgba(37, 99, 235, 0.6);
  background: rgba(37, 99, 235, 0.06);
}

.pick-name {
  font-weight: 900;
  color: #111827;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pick-code {
  font-size: 12px;
  color: #6b7280;
  flex: 0 0 auto;
}

. background: #fff;
  border-radius: 12px;
  height: 40px;
  padding: 0 14px;
  font-weight: 900;
  color: #111827;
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

.map-link {
  border: 0;
  padding: 0;
  margin-left: 6px;
  background: transparent;
  color: #2563eb;
  font-weight: 800;
  text-decoration: underline;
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

.hint {
  font-size: 12px;
  color: #6b7280;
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

.pick-btn:active {
  transform: translateY(1px);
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

.warn {
  margin-bottom: 10px;
  padding: 10px 12px;
  background: rgba(245, 158, 11, 0.12);
  border: 1px solid rgba(245, 158, 11, 0.22);
  color: #92400e;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 700;
}

.success {
  margin-top: 12px;
  border: 0;
  background: #16a34a;
  color: #fff;
  border-radius: 12px;
  height: 40px;
  width: 100%;
  font-weight: 900;
}

.success:disabled {
  opacity: 0.5;
}

.pre {
  margin-top: 8px;
  font-size: 12px;
  background: #f3f4f6;
  padding: 10px;
  border-radius: 12px;
  overflow: auto;
}

.imgs {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.img {
  width: 100%;
  height: 160px;
  object-fit: cover;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #f3f4f6;
}

.empty {
  color: #9ca3af;
  text-align: center;
  padding: 24px 0;
}
</style>
