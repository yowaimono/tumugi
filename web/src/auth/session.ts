export type Role = 'admin'

const TOKEN_KEY = 'tumugi_token'
const ROLE_KEY = 'tumugi_role'

function _safeJsonParse<T>(v: string): T | null {
  try {
    return JSON.parse(v) as T
  } catch {
    return null
  }
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)

  const role = getRoleFromToken(token)
  if (role) {
    localStorage.setItem(ROLE_KEY, role)
  }
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(ROLE_KEY)
}

export function getRole(): Role | '' {
  return (localStorage.getItem(ROLE_KEY) as Role) || ''
}

export function isLoggedIn(): boolean {
  return Boolean(getToken())
}

export function getRoleFromToken(token: string): Role | '' {
  const payload = decodeJwtPayload(token)
  const role = payload?.role
  if (role === 'admin') return role
  return ''
}

export function decodeJwtPayload(token: string): Record<string, unknown> | null {
  const parts = token.split('.')
  if (parts.length !== 3) return null
  const payloadPart = parts[1]
  if (!payloadPart) return null

  const base64 = payloadPart.replace(/-/g, '+').replace(/_/g, '/')
  try {
    const json = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => `%${`00${c.charCodeAt(0).toString(16)}`.slice(-2)}`)
        .join(''),
    )
    return _safeJsonParse<Record<string, unknown>>(json)
  } catch {
    return null
  }
}
