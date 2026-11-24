import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/http'
import type { User } from '@/types'

interface TokenResponse { access_token: string; user: User }

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const token = ref(localStorage.getItem('taskflow_access_token'))
  const ready = ref(false)

  async function loadMe() {
    if (!token.value) { ready.value = true; return }
    try {
      const { data } = await api.get<User>('/auth/me')
      user.value = data
    } catch {
      logout()
    } finally {
      ready.value = true
    }
  }
  async function login(email: string, password: string) {
    const { data } = await api.post<TokenResponse>('/auth/login', { email, password })
    setSession(data)
  }
  async function register(display_name: string, email: string, password: string) {
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Amsterdam'
    const { data } = await api.post<TokenResponse>('/auth/register', { display_name, email, password, timezone })
    setSession(data)
  }
  function setSession(data: TokenResponse) {
    token.value = data.access_token
    user.value = data.user
    localStorage.setItem('taskflow_access_token', data.access_token)
  }
  function logout() {
    token.value = null
    user.value = null
    localStorage.removeItem('taskflow_access_token')
  }
  return { user, token, ready, loadMe, login, register, logout }
})
