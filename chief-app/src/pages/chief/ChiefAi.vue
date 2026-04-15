<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getToken } from '../../auth/session'
import { http, resolveAssetUrl } from '../../api/http'
import MarkdownIt from 'markdown-it'
import DOMPurify from 'dompurify'

type Msg = {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: number
}

type SessionOut = {
  id: number
  title: string
  created_at: string
  updated_at: string
}

type MessageOut = {
  id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

const router = useRouter()

const list = ref<Msg[]>([])

const input = ref('')
const sending = ref(false)
const scroller = ref<HTMLDivElement | null>(null)

const ws = ref<WebSocket | null>(null)
const wsState = ref<'connecting' | 'open' | 'closed'>('connecting')
const wsError = ref('')

const sessions = ref<SessionOut[]>([])
const sessionsOpen = ref(false)
const loadingSessions = ref(false)
const currentSessionId = ref<number>(0)
const loadingHistory = ref(false)
const historyError = ref('')

const md = new MarkdownIt({ html: false, linkify: true, breaks: true })
const _defaultLinkOpen = md.renderer.rules.link_open
md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  const t = tokens[idx]
  if (t) {
    t.attrSet('target', '_blank')
    t.attrSet('rel', 'noopener noreferrer')
    const href = t.attrGet('href')
    if (href && href.startsWith('/static/')) {
      t.attrSet('href', resolveAssetUrl(href))
    }
  }
  if (_defaultLinkOpen) return _defaultLinkOpen(tokens, idx, options, env, self)
  return self.renderToken(tokens, idx, options)
}

const renderMd = (s: string): string => {
  const html = md.render(s || '')
  return DOMPurify.sanitize(html)
}

const back = async () => {
  await router.push('/')
}

const openSessions = async () => {
  sessionsOpen.value = true
  await refreshSessions()
}

const closeSessions = () => {
  sessionsOpen.value = false
}

function _id(): string {
  return `${Date.now()}_${Math.random().toString(16).slice(2)}`
}

async function scrollToBottom() {
  await nextTick()
  const el = scroller.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

function buildWsUrl(): string {
  const token = encodeURIComponent(getToken() || '')
  const apiBase = (import.meta as any).env?.VITE_API_BASE_URL || '/api'

  let origin = window.location.origin
  try {
    if (typeof apiBase === 'string' && apiBase.startsWith('http')) {
      origin = new URL(apiBase).origin
    }
  } catch {
  }

  const wsProto = origin.startsWith('https:') ? 'wss' : 'ws'
  const host = origin.replace(/^https?:\/\//, '')
  const sid = encodeURIComponent(String(currentSessionId.value || ''))
  return `${wsProto}://${host}/ws/chief/ai-chat?token=${token}&session_id=${sid}`
}

function connectWs() {
  wsError.value = ''
  wsState.value = 'connecting'

  if (!currentSessionId.value) {
    wsState.value = 'closed'
    wsError.value = '未选择会话'
    return
  }

  const url = buildWsUrl()
  const sock = new WebSocket(url)
  ws.value = sock

  sock.onopen = () => {
    wsState.value = 'open'
  }

  sock.onclose = () => {
    wsState.value = 'closed'
  }

  sock.onerror = () => {
    wsError.value = '连接异常'
  }

  sock.onmessage = async (ev) => {
    let data: any = null
    try {
      data = JSON.parse(String(ev.data || ''))
    } catch {
      return
    }

    if (!data || typeof data !== 'object') return
    const type = data.type
    if (type === 'delta') {
      const chunk = data.content
      if (typeof chunk !== 'string' || !chunk) return

      let last = list.value[list.value.length - 1]
      if (!last || last.role !== 'assistant' || !sending.value) {
        const m: Msg = { id: _id(), role: 'assistant', content: '', created_at: Date.now() }
        list.value.push(m)
        last = m
      }

      last.content += chunk
      await scrollToBottom()
      return
    }

    if (type === 'done') {
      sending.value = false
      await scrollToBottom()
      return
    }

    if (type === 'error') {
      sending.value = false
      const msg = typeof data.message === 'string' && data.message ? data.message : '服务异常'
      wsError.value = msg
      list.value.push({
        id: _id(),
        role: 'assistant',
        content: `错误：${msg}`,
        created_at: Date.now(),
      })
      await scrollToBottom()
    }
  }
}

const reconnect = async () => {
  try {
    ws.value?.close()
  } catch {
  }
  ws.value = null
  connectWs()
  await scrollToBottom()
}

async function refreshSessions() {
  loadingSessions.value = true
  try {
    const resp = await http.get('/chief/ai/sessions')
    sessions.value = (resp.data || []) as SessionOut[]
  } finally {
    loadingSessions.value = false
  }
}

async function createSession() {
  const resp = await http.post('/chief/ai/sessions')
  const s = resp.data as SessionOut
  await refreshSessions()
  await switchSession(s.id)
}

async function loadHistory(sessionId: number) {
  loadingHistory.value = true
  historyError.value = ''
  try {
    const resp = await http.get(`/chief/ai/sessions/${sessionId}/messages`)
    const arr = (resp.data || []) as MessageOut[]
    list.value = arr
      .filter((x) => x.role === 'user' || x.role === 'assistant')
      .map((x) => ({
        id: String(x.id),
        role: x.role,
        content: x.content,
        created_at: new Date(x.created_at).getTime(),
      }))

    if (list.value.length === 0) {
      list.value = [
        {
          id: 'm0',
          role: 'assistant',
          content:
            '我是巡检 AI 助手。你可以把任务情况发给我，例如：违规类型、现场情况、你准备怎么处理。我会给出建议与拍照要点。',
          created_at: Date.now(),
        },
      ]
    }
  } catch (e: any) {
    const msg = e?.response?.data?.detail
    historyError.value = typeof msg === 'string' && msg ? msg : '加载历史失败'
    list.value = []
  } finally {
    loadingHistory.value = false
  }
}

async function switchSession(sessionId: number) {
  if (sending.value) return
  if (!sessionId) return

  sessionsOpen.value = false
  currentSessionId.value = sessionId
  localStorage.setItem('tumugi_ai_session_id', String(sessionId))

  try {
    ws.value?.close()
  } catch {
  }
  ws.value = null

  await loadHistory(sessionId)
  connectWs()
  await scrollToBottom()
}

const send = async () => {
  const text = input.value.trim()
  if (!text || sending.value) return

  if (!ws.value || wsState.value !== 'open') {
    wsError.value = '未连接服务器'
    return
  }

  list.value.push({ id: _id(), role: 'user', content: text, created_at: Date.now() })
  input.value = ''
  await scrollToBottom()

  sending.value = true
  try {
    ws.value.send(JSON.stringify({ type: 'user', content: text }))
  } finally {
    await scrollToBottom()
  }
}

onMounted(() => {
  ;(async () => {
    await refreshSessions()
    const saved = Number(localStorage.getItem('tumugi_ai_session_id') || '')
    const picked = sessions.value.find((x) => x.id === saved)?.id || sessions.value[0]?.id
    if (picked) {
      await switchSession(picked)
      return
    }
    await createSession()
  })()
})

onBeforeUnmount(() => {
  try {
    ws.value?.close()
  } catch {
  }
  ws.value = null
})
</script>

<template>
  <div class="page">
    <div class="top">
      <button class="back" @click="back">←</button>
      <div class="top-mid">
        <div class="title">巡检 AI</div>
        <div class="desc">聊天模式（WS Stream）</div>
      </div>
      <div class="spacer" />
      <button class="sessions" @click="openSessions">会话</button>
    </div>

    <div ref="scroller" class="chat">
      <div v-for="m in list" :key="m.id" class="row" :class="m.role">
        <div v-if="m.role === 'assistant'" class="bubble md" v-html="renderMd(m.content)" />
        <div v-else class="bubble plain">{{ m.content }}</div>
      </div>
      <div v-if="sending" class="row assistant"><div class="bubble muted">思考中…</div></div>
      <div v-if="wsState === 'connecting'" class="row assistant"><div class="bubble muted">连接中…</div></div>
      <div v-if="wsState === 'closed'" class="row assistant">
        <div class="bubble muted">
          连接已断开
          <button class="link" @click="reconnect">重连</button>
        </div>
      </div>
      <div v-if="wsError" class="row assistant"><div class="bubble muted">{{ wsError }}</div></div>
    </div>

    <div class="composer">
      <textarea
        v-model="input"
        class="input"
        rows="1"
        placeholder="输入消息…"
        @keydown.enter.exact.prevent="send"
      />
      <button class="send" :disabled="sending || !input.trim()" @click="send">发送</button>
    </div>

    <div v-if="sessionsOpen" class="overlay" @click="closeSessions">
      <div class="panel" @click.stop>
        <div class="panel-head">
          <div>
            <div class="panel-title">历史会话</div>
            <div class="panel-sub">{{ currentSessionId ? `当前：#${currentSessionId}` : '未选择' }}</div>
          </div>
          <div class="panel-actions">
            <button class="mini" :disabled="loadingSessions" @click="refreshSessions">刷新</button>
            <button class="mini primary" @click="createSession">新建</button>
          </div>
        </div>

        <div v-if="loadingSessions" class="panel-muted">加载中…</div>
        <div v-else-if="sessions.length === 0" class="panel-muted">暂无会话</div>
        <div v-else class="session-list">
          <button
            v-for="s in sessions"
            :key="s.id"
            class="session-item"
            :class="{ active: s.id === currentSessionId }"
            @click="switchSession(s.id)"
          >
            <div class="si-title">{{ s.title || '会话' }}</div>
            <div class="si-sub">{{ new Date(s.updated_at).toLocaleString() }}</div>
          </button>
        </div>

        <div v-if="loadingHistory" class="panel-muted" style="margin-top: 10px">加载历史中…</div>
        <div v-if="historyError" class="panel-muted" style="margin-top: 10px">{{ historyError }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page {
  background: #f6f7fb;
  display: flex;
  flex-direction: column;
  height: 100%;
}

.top {
  flex: 0 0 auto;
  height: 56px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 12px;
  background: #fff;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}

.back {
  border: 0;
  background: #f3f4f6;
  border-radius: 12px;
  width: 40px;
  height: 40px;
  font-weight: 900;
}

.top-mid {
  display: flex;
  flex-direction: column;
}

.title {
  font-weight: 900;
  color: #111827;
}

.desc {
  margin-top: 2px;
  color: #6b7280;
  font-size: 12px;
}

.spacer {
  flex: 1;
}

.sessions {
  border: 0;
  height: 34px;
  padding: 0 12px;
  border-radius: 10px;
  background: rgba(75, 175, 160, 0.12);
  color: #0f766e;
  font-weight: 900;
}

.chat {
  flex: 1 1 auto;
  overflow: auto;
  padding: 12px;
}

.row {
  display: flex;
  margin-bottom: 10px;
}

.row.user {
  justify-content: flex-end;
}

.row.assistant {
  justify-content: flex-start;
}

.bubble {
  max-width: 85%;
  font-size: 13px;
  line-height: 1.55;
  padding: 10px 12px;
  border-radius: 14px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #fff;
  color: #111827;
  word-break: break-word;
}

.bubble.plain {
  white-space: pre-wrap;
}

.bubble.md {
  white-space: normal;
}

.bubble.md :deep(h1),
.bubble.md :deep(h2),
.bubble.md :deep(h3) {
  margin: 0.35em 0 0.25em;
  font-weight: 900;
  line-height: 1.25;
}

.bubble.md :deep(h1) {
  font-size: 16px;
}

.bubble.md :deep(h2) {
  font-size: 15px;
}

.bubble.md :deep(h3) {
  font-size: 14px;
}

.bubble.md :deep(p) {
  margin: 0.35em 0;
}

.bubble.md :deep(a) {
  color: #2563eb;
  font-weight: 800;
  text-decoration: underline;
}

.bubble.md :deep(ul),
.bubble.md :deep(ol) {
  margin: 0.4em 0 0.4em 1.2em;
  padding: 0;
}

.bubble.md :deep(li) {
  margin: 0.2em 0;
}

.bubble.md :deep(code) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
  font-size: 12px;
  background: rgba(17, 24, 39, 0.06);
  padding: 2px 6px;
  border-radius: 8px;
}

.bubble.md :deep(pre) {
  margin: 0.45em 0;
  padding: 10px;
  border-radius: 12px;
  background: #0b1220;
  color: #e5e7eb;
  overflow: auto;
}

.bubble.md :deep(pre code) {
  background: transparent;
  padding: 0;
  color: inherit;
}

.row.user .bubble {
  background: #4BAFA0;
  color: #fff;
  border-color: rgba(75, 175, 160, 0.35);
}

.bubble.muted {
  color: #6b7280;
}

.link {
  border: 0;
  background: transparent;
  color: #2563eb;
  font-weight: 900;
  margin-left: 8px;
  text-decoration: underline;
}

.composer {
  flex: 0 0 auto;
  display: flex;
  gap: 10px;
  padding: 10px;
  background: #fff;
  border-top: 1px solid rgba(0, 0, 0, 0.06);
}

.input {
  flex: 1;
  border-radius: 12px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  padding: 10px 12px;
  outline: none;
  resize: none;
  min-height: 40px;
  max-height: 120px;
}

.send {
  width: 72px;
  height: 40px;
  border-radius: 12px;
  border: 0;
  background: #16a34a;
  color: #fff;
  font-weight: 900;
}

.send:disabled {
  opacity: 0.5;
}

.overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  display: flex;
  justify-content: flex-end;
}

.panel {
  width: 84vw;
  max-width: 360px;
  height: 100vh;
  background: #fff;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.panel-title {
  font-weight: 900;
  color: #111827;
}

.panel-sub {
  margin-top: 4px;
  color: #6b7280;
  font-size: 12px;
}

.panel-actions {
  display: flex;
  gap: 8px;
}

.mini {
  border: 1px solid rgba(0, 0, 0, 0.08);
  background: #fff;
  height: 32px;
  padding: 0 10px;
  border-radius: 10px;
  font-weight: 900;
  color: #111827;
}

.mini.primary {
  border: 0;
  background: #16a34a;
  color: #fff;
}

.mini:disabled {
  opacity: 0.55;
}

.panel-muted {
  color: #6b7280;
  font-size: 13px;
}

.session-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow: auto;
  padding-right: 2px;
}

.session-item {
  text-align: left;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: #fff;
  border-radius: 12px;
  padding: 10px 12px;
}

.session-item.active {
  border-color: rgba(75, 175, 160, 0.5);
  background: rgba(75, 175, 160, 0.08);
}

.si-title {
  font-weight: 900;
  color: #111827;
  font-size: 13px;
}

.si-sub {
  margin-top: 4px;
  font-size: 12px;
  color: #6b7280;
}
</style>
