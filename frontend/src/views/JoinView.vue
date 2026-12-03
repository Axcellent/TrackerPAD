<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import ProgressSpinner from 'primevue/progressspinner'
import Button from 'primevue/button'
import { api, getErrorMessage } from '@/api/http'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const error = ref('')

onMounted(async () => {
  try {
    await api.post('/workspaces/join', { code: route.params.code })
    toast.add({
      severity: 'success',
      summary: 'Вы присоединились к пространству',
      life: 2200,
    })
    router.replace('/pad')
  } catch (reason) {
    error.value = getErrorMessage(reason)
  }
})
</script>

<template>
  <div class="join-page">
    <div v-if="!error" class="join-card">
      <ProgressSpinner style="width: 38px; height: 38px" stroke-width="4" />
      <h2>Принимаем приглашение</h2>
      <p>Проверяем ссылку и добавляем вас в рабочее пространство.</p>
    </div>

    <div v-else class="join-card">
      <i class="pi pi-exclamation-circle join-error-icon" />
      <h2>Не удалось присоединиться</h2>
      <p>{{ error }}</p>
      <Button label="Вернуться в PAD" @click="router.replace('/pad')" />
    </div>
  </div>
</template>