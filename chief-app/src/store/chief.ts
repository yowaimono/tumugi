import { computed, ref } from 'vue'
import { http } from '../api/http'

export type TaskStatus = 'pending' | 'accepted' | 'done'

export type ChiefTask = {
  id: number
  title: string | null
  category: string | null
  lon: number | null
  lat: number | null
  created_at: string
  status: TaskStatus
  feedback: string | null
  completion_images: string[]
  kind: string
}

export type ChiefNotification = {
  id: number
  type: string
  title: string
  content: string
  images: string[]
  created_at: string
  read: boolean
  task_id: number | null
}

export const tasks = ref<ChiefTask[]>([])
export const notifications = ref<ChiefNotification[]>([])
export const loading = ref(false)

export const unreadCount = computed(() => notifications.value.filter((n) => !n.read).length)

let _seeded = false

export function resetChiefStore(): void {
  _seeded = false
  tasks.value = []
  notifications.value = []
  loading.value = false
}

export async function ensureSeed(): Promise<void> {
  if (_seeded) return
  _seeded = true
  await Promise.all([fetchTasks(), fetchNotifications()])
}

export async function fetchTasks(): Promise<void> {
  try {
    const resp = await http.get('/chief/tasks')
    tasks.value = resp.data
  } catch {
    tasks.value = []
  }
}

export async function fetchNotifications(): Promise<void> {
  try {
    const resp = await http.get('/chief/notifications')
    notifications.value = resp.data
  } catch {
    notifications.value = []
  }
}

export function getTaskById(id: number): ChiefTask | undefined {
  return tasks.value.find((t) => t.id === id)
}

export async function acceptTask(id: number): Promise<void> {
  await http.post(`/chief/tasks/${id}/accept`)
  tasks.value = tasks.value.map((t) => (t.id === id ? { ...t, status: 'accepted' } : t))
}

export async function completeTask(id: number, feedback: string): Promise<void> {
  await http.post(`/chief/tasks/${id}/complete`, { feedback })
  tasks.value = tasks.value.map((t) => (t.id === id ? { ...t, status: 'done', feedback } : t))
}

export async function completeTaskWithImages(id: number, feedback: string, files: File[]): Promise<void> {
  const fd = new FormData()
  fd.append('feedback', feedback || '')
  for (const f of files.slice(0, 20)) {
    fd.append('files', f)
  }
  await http.post(`/chief/tasks/${id}/complete-with-images`, fd, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  await fetchTasks()
}

export async function markNotificationRead(id: number): Promise<void> {
  await http.post(`/chief/notifications/${id}/read`)
  notifications.value = notifications.value.map((n) => (n.id === id ? { ...n, read: true } : n))
}

export async function markAllNotificationsRead(): Promise<void> {
  await http.post('/chief/notifications/read-all')
  notifications.value = notifications.value.map((n) => ({ ...n, read: true }))
}

export async function clearAllNotifications(): Promise<void> {
  await http.delete('/chief/notifications')
  notifications.value = []
}
