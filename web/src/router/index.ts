import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { clearSession, getRole, getRoleFromToken, getToken, isLoggedIn } from '../auth/session'

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/admin' },
  {
    path: '/admin',
    component: () => import('../layouts/AdminLayout.vue'),
    meta: { requiresAuth: true, role: 'admin' },
    children: [
      { path: '', name: 'admin.dashboard', component: () => import('../pages/admin/AdminDashboard.vue') },
      { path: 'chiefs', name: 'admin.chiefs', component: () => import('../pages/admin/AdminChiefs.vue') },
      { path: 'dispatch', name: 'admin.dispatch', component: () => import('../pages/admin/AdminDispatch.vue') },
      { path: 'notifications', name: 'admin.notifications', component: () => import('../pages/admin/AdminNotifications.vue') },
      { path: 'feedbacks', name: 'admin.feedbacks', component: () => import('../pages/admin/AdminFeedbacks.vue') },
      { path: 'settings', name: 'admin.settings', component: () => import('../pages/admin/AdminSettings.vue') },
    ],
  },
  { path: '/admin/login', name: 'admin.login', component: () => import('../pages/admin/AdminLogin.vue') },
  { path: '/admin/register', name: 'admin.register', component: () => import('../pages/admin/AdminRegister.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  const requiresAuth = Boolean(to.meta?.requiresAuth)
  const requiredRole = (to.meta?.role as string | undefined) || ''

  if (!requiresAuth) {
    return true
  }

  if (!isLoggedIn()) {
    return { path: '/admin/login', query: { redirect: to.fullPath } }
  }

  const token = getToken()
  const role = getRole() || getRoleFromToken(token)

  if (requiredRole && role !== requiredRole) {
    clearSession()
    return { path: '/admin/login' }
  }

  return true
})

export default router
