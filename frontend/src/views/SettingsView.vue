<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Select from 'primevue/select'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const theme = ref(localStorage.getItem('taskflow_theme') || 'light')
const language = ref('ru')
const languageOptions = [{ label: 'Русский', value: 'ru' }]
const themeOptions = [{ label: 'Светлая', value: 'light' }, { label: 'Тёмная', value: 'dark' }]
const themeDescription = computed(() => theme.value === 'dark' ? 'Тёмная тема снижает яркость интерфейса.' : 'Светлая тема подходит для хорошо освещённых помещений.')

function setTheme(value: string) {
  theme.value = value
  localStorage.setItem('taskflow_theme', value)
  window.dispatchEvent(new CustomEvent('taskflow-theme-change', { detail: value }))
}
</script>

<template>
  <div class="settings-page">
    <header class="page-heading"><div><span class="eyebrow">PREFERENCES</span><h1>Настройки</h1></div></header>
    <div class="settings-grid">
      <section class="settings-card"><div class="settings-icon"><i class="pi pi-palette" /></div><div class="settings-card-content"><h2>Внешний вид</h2><p>Выберите тему интерфейса.</p><Select :model-value="theme" :options="themeOptions" option-label="label" option-value="value" @update:model-value="setTheme" /><small>{{ themeDescription }}</small></div></section>
      <section class="settings-card"><div class="settings-icon"><i class="pi pi-language" /></div><div class="settings-card-content"><h2>Язык</h2><p>Язык интерфейса приложения.</p><Select v-model="language" :options="languageOptions" option-label="label" option-value="value" /><small>На текущем этапе доступен только русский язык.</small></div></section>
      <section class="settings-card account-settings"><div class="settings-icon"><i class="pi pi-user" /></div><div class="settings-card-content"><h2>Аккаунт</h2><p>Данные текущего пользователя.</p><div class="account-row"><span>Имя</span><strong>{{ auth.user?.display_name }}</strong></div><div class="account-row"><span>Email</span><strong>{{ auth.user?.email }}</strong></div><div class="account-row"><span>Часовой пояс</span><strong>{{ auth.user?.timezone }}</strong></div></div></section>
    </div>
    <div class="settings-footnote"><i class="pi pi-info-circle" /> Настройки хранятся локально в браузере. Синхронизация настроек между устройствами пока не реализована.</div>
  </div>
</template>
