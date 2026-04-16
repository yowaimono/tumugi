<script setup lang="ts">
import { ref } from 'vue'
import { http } from '../../api/http'

type DivisionNode = {
  value: string
  label: string
  leaf?: boolean
}

const loading = ref(false)
const error = ref('')
const ok = ref('')

const form = ref({
  title: '新巡河任务',
  category: '',
  lon: undefined as number | undefined,
  lat: undefined as number | undefined,
})

const divisionPath = ref<string[]>([])

const divisionProps = {
  lazy: true,
  emitPath: true,
  value: 'value',
  label: 'label',
  lazyLoad: async (node: any, resolve: (data: DivisionNode[]) => void) => {
    const parentCode = node?.level === 0 ? null : (node?.value as string)
    try {
      const resp = await http.get('/admin/divisions', {
        params: {
          parent_code: parentCode,
          level: parentCode ? undefined : 1,
          limit: 2000,
        },
      })
      const items = (resp.data as any[]).map((d) => {
        const code = String(d.code)
        const level = Number(d.level)
        return {
          value: code,
          label: `${d.name}（${code}）`,
          leaf: level >= 5,
        } as DivisionNode
      })
      resolve(items)
    } catch {
      resolve([])
    }
  },
}

async function submit() {
  error.value = ''
  ok.value = ''

  const path = divisionPath.value || []
  if (!path.length) {
    error.value = '请选择行政区划'
    return
  }

  const divisionCode = path[path.length - 1]

  loading.value = true
  try {
    await http.post('/admin/dispatch-task', {
      kind: 'patrol',
      title: form.value.title,
      category: form.value.category || null,
      division_code: divisionCode,
      lon: form.value.lon ?? null,
      lat: form.value.lat ?? null,
    })
    ok.value = '已派单（系统将自动匹配最合适的河湖长）'
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '派单失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">按行政区划派单</div>
          <div class="sub">只选择区划即可，后端会自动匹配最精确/最近的河湖长账号</div>
        </div>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />
    <el-alert v-if="ok" :title="ok" type="success" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-form label-position="top" style="max-width: 720px">
      <el-form-item label="行政区划（懒加载）">
        <el-cascader v-model="divisionPath" :props="divisionProps" clearable style="width: 100%" />
      </el-form-item>

      <el-form-item label="任务标题">
        <el-input v-model="form.title" placeholder="请输入任务标题" />
      </el-form-item>

      <el-form-item label="分类（可选）">
        <el-input v-model="form.category" placeholder="如：乱堆、乱占、乱建…" />
      </el-form-item>

      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="经度 lon（可选）">
            <el-input-number v-model="form.lon" :precision="6" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="纬度 lat（可选）">
            <el-input-number v-model="form.lat" :precision="6" style="width: 100%" />
          </el-form-item>
        </el-col>
      </el-row>

      <el-button type="primary" :loading="loading" @click="submit">派单</el-button>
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
  font-weight: 700;
  font-size: 16px;
}

.sub {
  color: #6b7280;
  margin-top: 4px;
  font-size: 12px;
}
</style>
