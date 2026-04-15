<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { http } from '../../api/http'

type SettingsOut = {
  llm_base_url: string
  llm_model: string
  llm_api_key_set: boolean
  mcp_servers_json: string
}

const loading = ref(false)
const saving = ref(false)
const error = ref('')
const ok = ref('')

const s = ref<SettingsOut | null>(null)

const form = ref({
  llm_base_url: '',
  llm_model: '',
  llm_api_key: '',
  mcp_servers_json: '',
})

async function load() {
  loading.value = true
  error.value = ''
  ok.value = ''
  try {
    const resp = await http.get('/settings')
    const data = resp.data as SettingsOut
    s.value = data
    form.value.llm_base_url = data.llm_base_url || ''
    form.value.llm_model = data.llm_model || ''
    form.value.llm_api_key = ''
    form.value.mcp_servers_json = data.mcp_servers_json || ''
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '加载失败'
    s.value = null
  } finally {
    loading.value = false
  }
}

async function save() {
  saving.value = true
  error.value = ''
  ok.value = ''
  try {
    const payload: any = {
      llm_base_url: form.value.llm_base_url,
      llm_model: form.value.llm_model,
      mcp_servers_json: form.value.mcp_servers_json,
    }
    if (form.value.llm_api_key.trim()) payload.llm_api_key = form.value.llm_api_key

    const resp = await http.post('/settings', payload)
    ok.value = resp.data?.mcp_reloaded ? '保存成功（MCP 已重载）' : '保存成功'
    await load()
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    error.value = typeof msg === 'string' && msg ? msg : '保存失败'
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <el-card>
    <template #header>
      <div class="head">
        <div>
          <div class="title">系统设置</div>
          <div class="sub">对接后端 /api/settings</div>
        </div>
        <div class="actions">
          <el-button :loading="loading" @click="load">刷新</el-button>
          <el-button type="primary" :loading="saving" @click="save">保存</el-button>
        </div>
      </div>
    </template>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />
    <el-alert v-if="ok" :title="ok" type="success" show-icon :closable="false" style="margin-bottom: 12px" />

    <el-skeleton v-if="loading" :rows="6" animated />

    <el-form v-else label-position="top">
      <el-form-item label="LLM Base URL">
        <el-input v-model="form.llm_base_url" placeholder="例如：https://api.openai.com/v1" />
      </el-form-item>

      <el-form-item label="LLM Model">
        <el-input v-model="form.llm_model" placeholder="例如：gpt-4o-mini" />
      </el-form-item>

      <el-form-item label="LLM API Key">
        <el-input
          v-model="form.llm_api_key"
          type="password"
          show-password
          placeholder="留空表示不修改"
        />
        <div class="hint">当前状态：{{ s?.llm_api_key_set ? '已设置' : '未设置' }}</div>
      </el-form-item>

      <el-form-item label="MCP Servers JSON">
        <el-input v-model="form.mcp_servers_json" type="textarea" :rows="6" placeholder='[{"name":"filesystem","command":"npx","args":["-y","..."],"env":{}}]' />
        <div class="hint">保存后会尝试重载 MCP（若配置为空则不启用）。</div>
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
