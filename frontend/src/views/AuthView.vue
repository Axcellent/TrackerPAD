<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Password from 'primevue/password'
import { useAuthStore } from '@/stores/auth'
import { getErrorMessage } from '@/api/http'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const isRegister = computed(() => route.path === '/register')
const displayName = ref('')
const email = ref('')
const password = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true

  try {
    if (isRegister.value) {
      await auth.register(displayName.value, email.value, password.value)
    } else {
      await auth.login(email.value, password.value)
    }

    router.push(
      typeof route.query.redirect === 'string' ? route.query.redirect : '/pad',
    )
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось войти',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-decoration">
      <div class="auth-orbit orbit-one" />
      <div class="auth-orbit orbit-two" />
      <div class="auth-brand">
        <span class="brand-symbol">
          <i class="pi pi-sparkles" />
        </span>
        <span>taskflow</span>
      </div>
    </div>

    <div class="auth-form-side">
      <div class="auth-form-wrap">
        <div class="mobile-brand">
          <span class="brand-symbol">
            <i class="pi pi-sparkles" />
          </span>
          taskflow
        </div>

        <span class="eyebrow">
          {{ isRegister ? 'НАЧАТЬ РАБОТУ' : 'С ВОЗВРАЩЕНИЕМ' }}
        </span>
        <h2>{{ isRegister ? 'Создать аккаунт' : 'Войти в TaskFlow' }}</h2>

        <form class="form-stack auth-form" @submit.prevent="submit">
          <label v-if="isRegister">
            Имя
            <InputText
              v-model="displayName"
              autocomplete="name"
              placeholder="Как к вам обращаться"
              required
            />
          </label>

          <label>
            Email
            <InputText
              v-model="email"
              type="email"
              autocomplete="email"
              placeholder="you@example.com"
              required
            />
          </label>

          <label>
            Пароль
            <Password
              v-model="password"
              :feedback="isRegister"
              toggle-mask
              :input-props="{
                autocomplete: isRegister ? 'new-password' : 'current-password',
                required: true,
              }"
              placeholder="Не менее 8 символов"
            />
          </label>

          <Button
            type="submit"
            :label="isRegister ? 'Создать аккаунт' : 'Войти'"
            icon="pi pi-arrow-right"
            icon-pos="right"
            :loading="busy"
            class="auth-submit"
          />
        </form>

        <div class="auth-switch">
          {{ isRegister ? 'Уже есть аккаунт?' : 'Впервые здесь?' }}
          <router-link :to="isRegister ? '/login' : '/register'">
            {{ isRegister ? 'Войти' : 'Создать аккаунт' }}
          </router-link>
        </div>

        <p v-if="isRegister" class="auth-note">
          Email пока не подтверждается. Используйте адрес, к которому у вас есть
          доступ.
        </p>
      </div>
    </div>
  </div>
</template>