<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { http } from '../../api/http'

type AdminFeedbackOut = {
  id: number
  user_id: number
  username: string
  content: string
  images: string[]
  created_at: string
}

const loading = ref(false)
const error = ref('')
const list = ref<AdminFeedbackOut[]>([])

const count = computed(() => list.value.length)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const resp = await http.get('/admin/feedbacks', { params: { limit: 200 } })
    list.value = (resp.data || []) as AdminFeedbackOut[]
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '加载失败'
    list.value = []
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">问题反馈</div>
          <div class="sub">共 {{ count }} 条</div>
        </div>
        <el-button type="primary" :loading="loading" @click="load">刷新</el-button>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-table :data="list" v-loading="loading" style="width: 100%" border>
      <el-table-column prop="id" label="#" width="70" />
      <el-table-column prop="username" label="用户" width="160" />
      <el-table-column label="时间" width="200">
        <template #default="scope">
          {{ new Date(scope.row.created_at).toLocaleString() }}
        </template>
      </el-table-column>
      <el-table-column label="内容" min-width="360">
        <template #default="scope">
          <div class="content">{{ scope.row.content }}</div>
        </template>
      </el-table-column>
      <el-table-column label="图片" min-width="240">
        <template #default="scope">
          <div class="imgs" v-if="scope.row.images && scope.row.images.length">
            <el-image
              v-for="(u, i) in scope.row.images"
              :key="u + i"
              :src="u"
              :preview-src-list="scope.row.images"
              :initial-index="i"
              preview-teleported
              fit="cover"
              class="img"
            />
          </div>
          <span v-else class="muted">无</span>
        </template>
      </el-table-column>
    </el-table>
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

.content {
  white-space: pre-wrap;
  line-height: 1.5;
  color: #111827;
}

.imgs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.img {
  width: 56px;
  height: 56px;
  border-radius: 10px;
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.muted {
  color: #9ca3af;
}
</style>
