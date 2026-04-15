import axios from 'axios'
import { clearSession, getToken } from '../auth/session'
import { resetChiefStore } from '../store/chief'

export function apiOrigin(): string {
  const apiBase = import.meta.env.VITE_API_BASE_URL || '/api'
  try {
    if (typeof apiBase === 'string' && apiBase.startsWith('http')) {
      return new URL(apiBase).origin
    }
  } catch {
  }
  return window.location.origin
}

export function resolveAssetUrl(p?: string | null): string {
  const s = String(p || '').trim()
  if (!s) return ''
  if (s.startsWith('http://') || s.startsWith('https://')) return s
  const origin = apiOrigin()
  if (s.startsWith('/')) return `${origin}${s}`
  return `${origin}/${s}`
}

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 15000,
})

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (resp) => resp,
  (err) => {
    const status = err?.response?.status
    if (status === 401) {
      clearSession()
      resetChiefStore()
    }
    return Promise.reject(err)
  },
)
