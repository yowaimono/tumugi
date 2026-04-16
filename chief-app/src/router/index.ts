import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { clearSession, getRole, getRoleFromToken, getToken, isLoggedIn } from '../auth/session'
import { resetChiefStore } from '../store/chief'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    component: () => import('../layouts/ChiefLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'chief.home', component: () => import('../pages/chief/ChiefHome.vue') },
      {
        path: 'ai',
        name: 'chief.ai',
        component: () => import('../pages/chief/ChiefAi.vue'),
        meta: { hideHeader: true, hideTabbar: true, noMainPadding: true },
      },
      { path: 'notifications', name: 'chief.notifications', component: () => import('../pages/chief/ChiefNotifications.vue') },
      { path: 'notifications/:id', name: 'chief.notification_detail', component: () => import('../pages/chief/ChiefNotificationDetail.vue') },
      { path: 'tasks', name: 'chief.tasks', component: () => import('../pages/chief/ChiefTasks.vue') },
      { path: 'tasks/:id', name: 'chief.task_detail', component: () => import('../pages/chief/ChiefTaskDetail.vue') },
      { path: 'tasks/:id/map', name: 'chief.task_map', component: () => import('../pages/chief/ChiefTaskMap.vue') },
      { path: 'me', name: 'chief.me', component: () => import('../pages/chief/ChiefMe.vue') },
      { path: 'feedback', name: 'chief.feedback', component: () => import('../pages/chief/ChiefFeedback.vue') },
      { path: 'cache-clean', name: 'chief.cache_clean', component: () => import('../pages/chief/ChiefCacheClean.vue') },
      { path: 'settings', name: 'chief.settings', component: () => import('../pages/chief/ChiefSettings.vue') },
      { path: 'about', name: 'chief.about', component: () => import('../pages/chief/ChiefAbout.vue') },
    ],
  },
  { path: '/login', name: 'chief.login', component: () => import('../pages/chief/ChiefLogin.vue') },
  { path: '/register', name: 'chief.register', component: () => import('../pages/chief/ChiefRegister.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  const requiresAuth = Boolean(to.meta?.requiresAuth)

  if (!requiresAuth) return true

  if (!isLoggedIn()) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }

  const token = getToken()
  const role = getRole() || getRoleFromToken(token)
  if (role !== 'chief') {
    clearSession()
    resetChiefStore()
    return { path: '/login' }
  }

  return true
})

export default router
