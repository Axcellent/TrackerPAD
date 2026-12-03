<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Dialog from 'primevue/dialog'
import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import { useRouter } from 'vue-router'
import { api, getErrorMessage } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import type { Subtask } from '@/types'

interface ActiveTimer {
  id: number
  task_id: number
  subtask_id: number | null
  mode: 'countdown' | 'stopwatch'
  started_at: string
  planned_seconds: number | null
  elapsed_seconds: number
  remaining_seconds: number | null
}

const props = defineProps<{ taskId: number; subtasks: Subtask[] }>()

const emit = defineEmits<{ updated: [] }>()

const toast = useToast()
const auth = useAuthStore()
const router = useRouter()

const mode = ref<'stopwatch' | 'countdown'>('stopwatch')
const plannedMinutes = ref(25)
const selectedSubtask = ref<number | null>(null)
const active = ref<ActiveTimer | null>(null)
const now = ref(Date.now())
const busy = ref(false)
const manualDialog = ref(false)
const manualStart = ref('')
const manualEnd = ref('')
const manualNote = ref('')

let interval: number | undefined

const subtaskOptions = computed(() => [
  { label: 'Вся задача', value: null },
  ...props.subtasks
    .filter((s) => !s.completed)
    .map((s) => ({ label: s.title, value: s.id })),
])

const elapsed = computed(() =>
  active.value
    ? Math.max(
        0,
        Math.floor((now.value - new Date(active.value.started_at).getTime()) / 1000),
      )
    : 0,
)

const remaining = computed(() =>
  active.value?.mode === 'countdown' && active.value.planned_seconds != null
    ? Math.max(0, active.value.planned_seconds - elapsed.value)
    : null,
)

const displaySeconds = computed(() => remaining.value ?? elapsed.value)

const timerLabel = computed(
  () =>
    `${String(Math.floor(displaySeconds.value / 3600)).padStart(2, '0')}:${String(
      Math.floor((displaySeconds.value % 3600) / 60),
    ).padStart(2, '0')}:${String(displaySeconds.value % 60).padStart(2, '0')}`,
)

async function loadActive() {
  try {
    const { data } = await api.get<ActiveTimer | null>('/time/timer/active')
    active.value = data
    await auth.loadMe()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Таймер',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function start() {
  busy.value = true

  try {
    const payload = {
      task_id: props.taskId,
      subtask_id: selectedSubtask.value,
      mode: mode.value,
      planned_seconds:
        mode.value === 'countdown' ? plannedMinutes.value * 60 : null,
    }
    const { data } = await api.post<ActiveTimer>('/time/timer/start', payload)

    active.value = data
    toast.add({
      severity: 'success',
      summary: 'Учёт времени запущен',
      life: 1800,
    })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось запустить таймер',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busy.value = false
  }
}

async function stop() {
  if (!active.value) return

  busy.value = true

  try {
    await api.post('/time/timer/stop')
    await auth.loadMe()
    active.value = null
    emit('updated')
    toast.add({ severity: 'success', summary: 'Время сохранено', life: 1800 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось остановить таймер',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busy.value = false
  }
}

function openManual() {
  const nowDate = new Date()
  const earlier = new Date(nowDate.getTime() - 30 * 60 * 1000)
  const localInput = (d: Date) =>
    new Date(d.getTime() - d.getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 16)

  manualStart.value = localInput(earlier)
  manualEnd.value = localInput(nowDate)
  manualDialog.value = true
}

async function saveManual() {
  try {
    await api.post('/time/manual', {
      task_id: props.taskId,
      subtask_id: selectedSubtask.value,
      started_at: new Date(manualStart.value).toISOString(),
      ended_at: new Date(manualEnd.value).toISOString(),
      note: manualNote.value,
    })

    manualDialog.value = false
    manualNote.value = ''
    emit('updated')
    toast.add({ severity: 'success', summary: 'Запись добавлена', life: 1800 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось добавить запись',
      detail: getErrorMessage(error),
      life: 4000,
    })
  }
}

onMounted(async () => {
  await loadActive()
  interval = window.setInterval(() => {
    now.value = Date.now()
  }, 500)
})

onBeforeUnmount(() => {
  if (interval) window.clearInterval(interval)
})

// A countdown is based on the persisted server start timestamp, not an in-memory
// decrementing counter. Thus refreshing the page does not reset the timer;
// auto-stop occurs when the browser observes zero.
watch(remaining, (value) => {
  if (value === 0 && active.value) {
    if (active.value.task_id === props.taskId) void stop()
    else void loadActive()
  }
})
</script>

<template>
  <section class="timer-panel">
    <div class="timer-header">
      <div>
        <span class="eyebrow">ФОКУС-СЕССИЯ</span>
        <h3>Учёт рабочего времени</h3>
      </div>
      <span v-if="active" class="live-indicator">
        <i />
        Идёт запись
      </span>
    </div>

    <div class="timer-display" :class="{ running: active }">
      {{ timerLabel }}
    </div>

    <div v-if="active" class="timer-status">
      {{
        active.task_id !== taskId
          ? `Запущена другая задача #${active.task_id}`
          : active.mode === 'countdown'
            ? 'До завершения таймера'
            : 'Прошло времени'
      }}
      · {{ active.subtask_id ? 'Подзадача' : 'Задача целиком' }}
    </div>

    <div v-else class="timer-controls">
      <Select
        v-model="mode"
        :options="[
          { label: 'Секундомер', value: 'stopwatch' },
          { label: 'Таймер', value: 'countdown' },
        ]"
        option-label="label"
        option-value="value"
        class="timer-select"
      />

      <InputNumber
        v-if="mode === 'countdown'"
        v-model="plannedMinutes"
        :min="1"
        :max="1440"
        suffix=" мин"
        :show-buttons="true"
        input-class="timer-number"
      />
    </div>

    <div class="timer-subtask">
      <Select
        v-model="selectedSubtask"
        :options="subtaskOptions"
        option-label="label"
        option-value="value"
        placeholder="Цель сессии"
        class="w-full"
      />
    </div>

    <div class="timer-actions">
      <Button
        v-if="!active"
        label="Запустить"
        icon="pi pi-play"
        :loading="busy"
        @click="start"
      />

      <Button
        v-else-if="active.task_id !== taskId"
        label="Открыть активную задачу"
        icon="pi pi-arrow-right"
        severity="secondary"
        outlined
        @click="router.push(`/tasks/${active.task_id}`)"
      />

      <Button
        v-else
        label="Остановить и сохранить"
        icon="pi pi-stop"
        severity="danger"
        :loading="busy"
        @click="stop"
      />

      <Button
        label="Добавить вручную"
        icon="pi pi-plus"
        severity="secondary"
        text
        @click="openManual"
      />
    </div>

    <Dialog
      v-model:visible="manualDialog"
      modal
      header="Добавить время вручную"
      :style="{ width: 'min(440px, 94vw)' }"
    >
      <div class="form-stack">
        <label>
          Начало
          <InputText v-model="manualStart" type="datetime-local" />
        </label>

        <label>
          Окончание
          <InputText v-model="manualEnd" type="datetime-local" />
        </label>

        <label>
          Комментарий
          <InputText v-model="manualNote" placeholder="Необязательно" />
        </label>
      </div>

      <template #footer>
        <Button
          label="Отмена"
          severity="secondary"
          text
          @click="manualDialog = false"
        />
        <Button label="Сохранить" @click="saveManual" />
      </template>
    </Dialog>
  </section>
</template>