<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Toast from 'primevue/toast'
import { useAuthStore } from '@/stores/auth'
import { useWorkspaceStore } from '@/stores/workspaces'
import { api } from '@/api/http'

const auth = useAuthStore()
const workspaceStore = useWorkspaceStore()
const route = useRoute()
const router = useRouter()
const showRail = computed(() => Boolean(route.meta.auth))

const isDark = ref(false)

function syncTheme() {
  isDark.value = localStorage.getItem('taskflow_theme') === 'dark'
}
function onThemeChange(event: Event) {
  isDark.value = (event as CustomEvent<string>).detail === 'dark'
}

onMounted(async () => {
  syncTheme()
  window.addEventListener('taskflow-theme-change', onThemeChange)
  if (auth.token) {
    await workspaceStore.loadWorkspaces()
    try { await api.get('/time/timer/active'); await auth.loadMe() } catch { /* optional */ }
  }
})
onUnmounted(() => window.removeEventListener('taskflow-theme-change', onThemeChange))

watch(() => auth.user?.id, async (id) => { if (id) await workspaceStore.loadWorkspaces() })

function go(path: string) { router.push(path) }
function logout() { auth.logout(); router.push('/login') }
function compactExperience(value: number) { return value >= 10000 ? `${(value / 1000).toFixed(1)}k` : String(value) }
</script>

<template>
  <div class="app-shell" :class="{ 'app-dark': isDark }">
    <Toast position="bottom-right" />
    <main class="app-main"><router-view /></main>
    <aside v-if="showRail" class="right-rail">
      <button class="rail-brand" title="TaskFlow" @click="go('/pad')"><i class="pi pi-sparkles" /></button>
      <div class="rail-spacer" />
      <button class="rail-item" title="Профиль" :class="{ active: route.path === '/profile' }" @click="go('/profile')"><i class="pi pi-user" /></button>
      <button class="rail-item" title="Рабочие пространства" :class="{ active: ['/pad'].includes(route.path) || route.path.startsWith('/workspaces') || route.path.startsWith('/tasks') }" @click="go('/pad')"><i class="pi pi-th-large" /></button>
      <button class="rail-item" title="Настройки" :class="{ active: route.path === '/settings' }" @click="go('/settings')"><i class="pi pi-cog" /></button>
      <div class="rail-spacer" />
      <button class="rail-item" title="Выйти" @click="logout"><i class="pi pi-sign-out" /></button>
      <div class="rail-user-progress" :title="`Ранг ${auth.user?.rank_level ?? 1} · ${auth.user?.experience ?? 0} опыта`">
        <div class="rail-rank"><i class="pi pi-star-fill" /> {{ auth.user?.rank_level ?? 1 }}</div>
        <div class="rail-user-line">
          <div class="rail-avatar">{{ auth.user?.display_name?.slice(0, 1).toUpperCase() || 'U' }}</div>
          <span class="rail-experience"><i class="pi pi-bolt" /> {{ compactExperience(auth.user?.experience ?? 0) }}</span>
        </div>
      </div>
    </aside>
  </div>
</template>