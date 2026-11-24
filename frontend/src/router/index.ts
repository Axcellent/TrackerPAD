import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import AuthView from '@/views/AuthView.vue'
import WorkspaceView from '@/views/WorkspaceView.vue'
import TaskView from '@/views/TaskView.vue'
import ProfileView from '@/views/ProfileView.vue'
import SettingsView from '@/views/SettingsView.vue'
import JoinView from '@/views/JoinView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: AuthView, meta: { guest: true } },
    { path: '/register', component: AuthView, meta: { guest: true, register: true } },
    { path: '/', redirect: '/pad' },
    { path: '/pad', component: WorkspaceView, meta: { auth: true, pad: true } },
    { path: '/workspaces/:workspaceId', component: WorkspaceView, meta: { auth: true } },
    { path: '/tasks/:taskId', component: TaskView, meta: { auth: true } },
    { path: '/profile', component: ProfileView, meta: { auth: true } },
    { path: '/settings', component: SettingsView, meta: { auth: true } },
    { path: '/join/:code', component: JoinView, meta: { auth: true } },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.ready) await auth.loadMe()
  if (to.meta.auth && !auth.token) return { path: '/login', query: { redirect: to.fullPath } }
  if (to.meta.guest && auth.token) return '/pad'
})

export default router
