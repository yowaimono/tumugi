<script setup lang="ts">
import { ref } from 'vue'
import { http } from '../../api/http'

type UploadFile = {
  name: string
  raw?: File
}

const title = ref('')
const content = ref('')
const files = ref<File[]>([])

const sending = ref(false)
const error = ref('')
const ok = ref('')

const beforeUpload = (file: File) => {
  files.value.push(file)
  return false
}

const onRemove = (file: UploadFile) => {
  const name = file?.name || ''
  files.value = files.value.filter((f) => f.name !== name)
}

async function send() {
  sending.value = true
  error.value = ''
  ok.value = ''
  try {
    if (!title.value.trim()) {
      error.value = '请输入标题'
      return
    }

    const fd = new FormData()
    fd.append('title', title.value.trim())
    fd.append('content', content.value || '')
    for (const f of files.value.slice(0, 20)) {
      fd.append('files', f)
    }

    const resp = await http.post('/admin/notifications/broadcast', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })

    ok.value = `已推送给 ${resp.data?.count ?? 0} 个河湖长`
    title.value = ''
    content.value = ''
    files.value = []
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '推送失败'
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">通知发布</div>
          <div class="sub">推送给所有河湖长（标题 / 内容 / 多图）</div>
        </div>
        <div class="actions">
          <el-button type="primary" :loading="sending" @click="send">立即推送</el-button>
        </div>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />
    <el-alert v-if="ok" :title="ok" type="success" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-form label-position="top">
      <el-form-item label="标题">
        <el-input v-model="title" maxlength="80" show-word-limit placeholder="例如：汛期巡查提醒" />
      </el-form-item>

      <el-form-item label="内容">
        <el-input v-model="content" type="textarea" :rows="6" placeholder="输入通知内容（可选）" />
      </el-form-item>

      <el-form-item label="图片（可选，多张）">
        <el-upload
          action="#"
          list-type="picture-card"
          :auto-upload="false"
          :before-upload="beforeUpload"
          :on-remove="onRemove"
          :limit="20"
        >
          <el-icon><Plus /></el-icon>
        </el-upload>
        <div class="hint">最多 20 张。图片会保存到 server storage 并通过 /static 访问。</div>
      </el-form-item>
    </el-form>
  </el-card>
</template>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.title {
  font-weight: 800;
}

.sub {
  margin-top: 2px;
  font-size: 12px;
  color: #6b7280;
}

.hint {
  margin-top: 6px;
  font-size: 12px;
  color: #6b7280;
}
</style>
