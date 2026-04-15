<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { http } from '../../api/http'

type ChiefAccount = {
  id: number
  username: string
  division_code?: string | null
  chief_level?: number | null
  division_name?: string | null
  created_at: string
}

type ChiefsPageOut = {
  items: ChiefAccount[]
  total: number
  page: number
  page_size: number
}

const loading = ref(false)
const list = ref<ChiefAccount[]>([])

const page = ref(1)
const pageSize = ref(50)
const total = ref(0)

const q = ref('')
const chiefLevel = ref<number | null>(null)
const filterDivisionCode = ref<string | null>(null)

type DivisionNode = {
  value: string
  label: string
  leaf?: boolean
}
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

const createOpen = ref(false)
const resetOpen = ref(false)
const assignDivisionOpen = ref(false)

const createForm = ref({
  username: '',
  password: '',
})

const resetTarget = ref<ChiefAccount | null>(null)
const resetPassword = ref('')
const resetPassword2 = ref('')

const assignDivisionTarget = ref<ChiefAccount | null>(null)
const assignDivisionPath = ref<string[]>([])
const assignDivisionLevel = ref<number | null>(null)
const error = ref('')

const chiefsCount = computed(() => total.value)

async function refresh() {
  loading.value = true
  try {
    const resp = await http.get('/admin/chiefs/page', {
      params: {
        page: page.value,
        page_size: pageSize.value,
        q: q.value.trim() || undefined,
        division_code: filterDivisionCode.value || undefined,
        chief_level: chiefLevel.value ?? undefined,
      },
    })
    const data = resp.data as ChiefsPageOut
    list.value = data.items || []
    total.value = Number(data.total || 0)
  } finally {
    loading.value = false
  }
}

function onFilterDivisionChange(v: string[] | string | null) {
  const path = Array.isArray(v) ? v : []
  divisionPath.value = path
  filterDivisionCode.value = path.length ? (path[path.length - 1] ?? null) : null
  page.value = 1
  void refresh()
}

function doSearch() {
  page.value = 1
  void refresh()
}

function resetFilters() {
  q.value = ''
  chiefLevel.value = null
  divisionPath.value = []
  filterDivisionCode.value = null
  page.value = 1
  void refresh()
}

function onPageChange(p: number) {
  page.value = p
  void refresh()
}

function onPageSizeChange(s: number) {
  pageSize.value = s
  page.value = 1
  void refresh()
}

function openAssignDivision(row: ChiefAccount) {
  assignDivisionTarget.value = row
  assignDivisionPath.value = row.division_code ? [String(row.division_code)] : []
  assignDivisionLevel.value = row.chief_level ?? null
  error.value = ''
  assignDivisionOpen.value = true
}

async function doAssignDivision() {
  error.value = ''
  if (!assignDivisionTarget.value) return
  const path = assignDivisionPath.value || []
  if (!path.length) {
    error.value = '请选择行政区划'
    return
  }
  const code = path[path.length - 1]
  const lvl = assignDivisionLevel.value
  loading.value = true
  try {
    await http.put(`/admin/chiefs/${assignDivisionTarget.value.id}/assign-division`, {
      division_code: code,
      chief_level: lvl ?? undefined,
    })
    assignDivisionOpen.value = false
    await refresh()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '分配失败'
  } finally {
    loading.value = false
  }
}

async function createChief() {
  error.value = ''
  if (!createForm.value.username.trim()) {
    error.value = '请输入用户名'
    return
  }
  if (createForm.value.password.length < 6) {
    error.value = '密码至少 6 位'
    return
  }

  loading.value = true
  try {
    await http.post('/admin/chiefs', {
      username: createForm.value.username,
      password: createForm.value.password,
      division_code: null,
      chief_level: null,
    })
    createOpen.value = false
    createForm.value = {
      username: '',
      password: '',
    }
    await refresh()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '创建失败'
  } finally {
    loading.value = false
  }
}

function openReset(row: ChiefAccount) {
  resetTarget.value = row
  resetPassword.value = ''
  resetPassword2.value = ''
  error.value = ''
  resetOpen.value = true
}

async function doReset() {
  error.value = ''
  if (!resetTarget.value) return
  if (resetPassword.value.length < 6) {
    error.value = '密码至少 6 位'
    return
  }
  if (resetPassword.value !== resetPassword2.value) {
    error.value = '两次输入的密码不一致'
    return
  }
  loading.value = true
  try {
    await http.post(`/admin/chiefs/${resetTarget.value.id}/reset-password`, { password: resetPassword.value })
    resetOpen.value = false
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '重置失败'
  } finally {
    loading.value = false
  }
}

onMounted(refresh)
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">河湖长账号</div>
          <div class="sub">共 {{ chiefsCount }} 个</div>
        </div>
        <div class="actions">
          <el-button type="primary" @click="createOpen = true">创建河湖长</el-button>
        </div>
      </div>

      <div style="margin-top: 12px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center">
        <el-input v-model="q" placeholder="按用户名/行政区划搜索" style="width: 240px" clearable @keyup.enter="doSearch" />
        <el-select v-model="chiefLevel" placeholder="级别" clearable style="width: 160px" @change="doSearch">
          <el-option :value="1" label="省级" />
          <el-option :value="2" label="市级" />
          <el-option :value="3" label="县级" />
          <el-option :value="4" label="乡镇" />
          <el-option :value="5" label="村级" />
        </el-select>
        <el-cascader
          v-model="divisionPath"
          :props="divisionProps"
          clearable
          placeholder="选择行政区划（懒加载）"
          style="width: 420px"
          @change="onFilterDivisionChange"
        />
        <el-button @click="doSearch">查询</el-button>
        <el-button plain @click="resetFilters">
          重置
        </el-button>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-table :data="list" v-loading="loading" border style="width: 100%">
      <el-table-column prop="id" label="ID" width="90" />
      <el-table-column prop="username" label="用户名" min-width="160" />
      <el-table-column label="行政区划" min-width="260">
        <template #default="{ row }">
          <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap">
            <el-tag v-if="row.chief_level" size="small" type="info">L{{ row.chief_level }}</el-tag>
            <span v-if="row.division_name">{{ row.division_name }}</span>
            <span v-else class="muted">未设置</span>
            <span v-if="row.division_code" class="muted">（{{ row.division_code }}）</span>
            <el-button size="small" plain @click="openAssignDivision(row)">设置</el-button>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" min-width="200">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openReset(row)">重置密码</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div style="margin-top: 12px; display: flex; justify-content: flex-end">
      <el-pagination
        background
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[20, 50, 100, 200]"
        @current-change="onPageChange"
        @size-change="onPageSizeChange"
      />
    </div>
  </el-card>

  <el-dialog v-model="createOpen" title="创建河湖长" width="720px">
    <el-form label-position="top">
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="用户名">
            <el-input v-model="createForm.username" autocomplete="username" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="初始密码">
            <el-input v-model="createForm.password" type="password" autocomplete="new-password" show-password />
          </el-form-item>
        </el-col>
      </el-row>

      <el-alert title="创建后请在列表中为账号设置行政区划，并使用按区划派单" type="info" show-icon :closable="false" style="margin: 12px 0" />
    </el-form>

    <template #footer>
      <el-button @click="createOpen = false">取消</el-button>
      <el-button type="primary" :loading="loading" @click="createChief">创建</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="resetOpen" title="重置密码" width="520px">
    <div class="muted" style="margin-bottom: 10px">
      目标：{{ resetTarget?.username }}（ID: {{ resetTarget?.id }}）
    </div>
    <el-form label-position="top">
      <el-form-item label="新密码">
        <el-input v-model="resetPassword" type="password" autocomplete="new-password" show-password />
      </el-form-item>
      <el-form-item label="确认新密码">
        <el-input v-model="resetPassword2" type="password" autocomplete="new-password" show-password />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="resetOpen = false">取消</el-button>
      <el-button type="primary" :loading="loading" @click="doReset">确定</el-button>
    </template>
  </el-dialog>


  <el-dialog v-model="assignDivisionOpen" title="设置行政区划" width="560px">
    <div class="muted" style="margin-bottom: 10px">
      目标：{{ assignDivisionTarget?.username }}（ID: {{ assignDivisionTarget?.id }}）
    </div>
    <el-form label-position="top">
      <el-form-item label="选择行政区划（懒加载）">
        <el-cascader v-model="assignDivisionPath" :props="divisionProps" clearable style="width: 100%" />
        <div class="muted" style="margin-top: 6px">选择最精确的行政区划（比如村级 12 位 code）。</div>
      </el-form-item>
      <el-form-item label="级别（可选）">
        <el-select v-model="assignDivisionLevel" placeholder="不填则自动使用区划级别" clearable style="width: 100%">
          <el-option :value="1" label="省级" />
          <el-option :value="2" label="市级" />
          <el-option :value="3" label="县级" />
          <el-option :value="4" label="乡镇" />
          <el-option :value="5" label="村级" />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="assignDivisionOpen = false">取消</el-button>
      <el-button type="primary" :loading="loading" @click="doAssignDivision">确定</el-button>
    </template>
  </el-dialog>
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

.muted {
  font-size: 12px;
  color: #6b7280;
}
</style>
