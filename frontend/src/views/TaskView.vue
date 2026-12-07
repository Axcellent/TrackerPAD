<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import Select from 'primevue/select'
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import DatePicker from 'primevue/datepicker'
import MultiSelect from 'primevue/multiselect'
import TimerPanel from '@/components/TimerPanel.vue'
import { api, getErrorMessage } from '@/api/http'
import type { Task, Subtask, Tag } from '@/types'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()

const task = ref<Task | null>(null)
const loading = ref(true)
const subtaskTitle = ref('')
const subtaskMinutes = ref(0)
const subtaskEditVisible = ref(false)
const editingSubtaskId = ref<number | null>(null)
const editingSubtaskTitle = ref('')
const editingSubtaskMinutes = ref(0)
const editVisible = ref(false)
const editBusy = ref(false)
const dependenciesVisible = ref(false)
const draggedSubtaskId = ref<number | null>(null)

const workspaceMembers = ref<
  { id: number; display_name: string; email: string; role: string }[]
>([])
const workspaceTags = ref<Tag[]>([])
const dependencyCandidates = ref<Task[]>([])
const dependencyTaskId = ref<number | null>(null)
const sectionRole = ref<string | null>(null)
const timeEntries = ref<any[]>([])

const dependencies = ref<{
  depends_on: { id: number; title: string; completed: boolean }[]
  depended_by: { id: number; title: string; completed: boolean }[]
} | null>(null)

const draft = ref({
  title: '',
  description_md: '',
  user_priority: 'medium' as 'high' | 'medium' | 'low',
  complexity: 3,
  estimated_minutes: 60,
  deadline: null as Date | null,
  curator_id: null as number | null,
  assignee_id: null as number | null,
  tag_ids: [] as number[],
})

const htmlDescription = computed(() =>
  DOMPurify.sanitize(marked.parse(task.value?.description_md || '') as string),
)

const progress = computed(() =>
  task.value?.total_subtasks
    ? Math.round((task.value.completed_subtasks / task.value.total_subtasks) * 100)
    : task.value?.completed
      ? 100
      : 0,
)

const workspaceRole = computed(
  () =>
    workspaceMembers.value.find((member) => member.id === auth.user?.id)?.role || null,
)

const canEditTask = computed(() =>
  Boolean(
    task.value &&
      (['owner', 'moderator', 'participant'].includes(workspaceRole.value || '') ||
        sectionRole.value === 'participant' ||
        task.value.assignee_id === auth.user?.id ||
        task.value.curator_id === auth.user?.id),
  ),
)

const canDeleteTask = computed(() =>
  Boolean(
    task.value &&
      (task.value.created_by === auth.user?.id ||
        ['owner', 'moderator', 'participant'].includes(workspaceRole.value || '') ||
        sectionRole.value === 'participant'),
  ),
)

const canCompleteTask = computed(() =>
  Boolean(
    task.value &&
      (task.value.curator_id === null ||
        task.value.curator_id === auth.user?.id ||
        ['owner', 'moderator'].includes(workspaceRole.value || '')),
  ),
)

async function loadTask() {
  loading.value = true

  try {
    const { data } = await api.get<Task>(`/tasks/${route.params.taskId}`)
    task.value = data

    const [membersResult, tagsResult, tasksResult, sectionMembersResult] =
      await Promise.allSettled([
        api.get(`/workspaces/${data.workspace_id}/members`),
        api.get<Tag[]>(`/workspaces/${data.workspace_id}/tags`),
        api.get<Task[]>(`/workspaces/${data.workspace_id}/tasks`, {
          params: { include_completed: true },
        }),
        api.get(`/sections/${data.section_id}/members`),
      ])

    if (membersResult.status === 'fulfilled') {
      workspaceMembers.value = membersResult.value.data
    }

    if (tagsResult.status === 'fulfilled') {
      workspaceTags.value = tagsResult.value.data
    }

    if (tasksResult.status === 'fulfilled') {
      dependencyCandidates.value = tasksResult.value.data.filter(
        (item) => item.id !== data.id,
      )
    }

    if (sectionMembersResult.status === 'fulfilled') {
      const sectionMembers = sectionMembersResult.value.data as Array<{
        id: number
        role: string
      }>
      sectionRole.value =
        sectionMembers.find((member) => member.id === auth.user?.id)?.role ?? null
    }
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось открыть задачу',
      detail: getErrorMessage(error),
      life: 4000,
    })
    router.push('/pad')
  } finally {
    loading.value = false
  }
}

async function refreshTask() {
  await loadTask()
}

function openEdit() {
  if (!task.value) return

  draft.value = {
    title: task.value.title,
    description_md: task.value.description_md,
    user_priority: task.value.user_priority,
    complexity: task.value.complexity,
    estimated_minutes: task.value.estimated_minutes,
    deadline: task.value.deadline
      ? new Date(`${task.value.deadline}T00:00:00`)
      : null,
    curator_id: task.value.curator_id,
    assignee_id: task.value.assignee_id,
    tag_ids: task.value.tags.map((tag) => tag.id),
  }

  editVisible.value = true
}

function dateISO(date: Date | null) {
  if (!date) return null

  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')

  return `${y}-${m}-${d}`
}

async function saveEdit() {
  if (!task.value) return

  editBusy.value = true

  try {
    await api.patch(`/tasks/${task.value.id}`, {
      ...draft.value,
      deadline: dateISO(draft.value.deadline),
    })

    editVisible.value = false
    await refreshTask()

    toast.add({
      severity: 'success',
      summary: 'Изменения сохранены',
      life: 1800,
    })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось сохранить',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    editBusy.value = false
  }
}

async function addSubtask() {
  if (!task.value || !subtaskTitle.value.trim()) return

  try {
    await api.post(`/tasks/${task.value.id}/subtasks`, {
      title: subtaskTitle.value.trim(),
      estimated_minutes: subtaskMinutes.value,
    })

    subtaskTitle.value = ''
    subtaskMinutes.value = 0
    await refreshTask()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось добавить подзадачу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

function openSubtaskEdit(item: Subtask) {
  editingSubtaskId.value = item.id
  editingSubtaskTitle.value = item.title
  editingSubtaskMinutes.value = item.estimated_minutes
  subtaskEditVisible.value = true
}

async function saveSubtaskEdit() {
  if (editingSubtaskId.value === null || !editingSubtaskTitle.value.trim()) {
    return
  }

  try {
    await api.patch(`/subtasks/${editingSubtaskId.value}`, {
      title: editingSubtaskTitle.value.trim(),
      estimated_minutes: editingSubtaskMinutes.value,
    })

    subtaskEditVisible.value = false
    await refreshTask()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось изменить подзадачу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function deleteSubtask(item: Subtask) {
  if (!window.confirm(`Удалить подзадачу «${item.title}»?`)) return

  try {
    await api.delete(`/subtasks/${item.id}`)
    await refreshTask()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось удалить подзадачу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function toggleSubtask(item: Subtask, checked: boolean) {
  try {
    await api.patch(`/subtasks/${item.id}`, { completed: checked })
    await refreshTask()

    if (checked) {
      await auth.loadMe()
    }
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось обновить подзадачу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function persistSubtaskOrder(ordered: Subtask[]) {
  try {
    for (const [index, subtask] of ordered.entries()) {
      await api.patch(`/subtasks/${subtask.id}`, { position: index })
    }

    await refreshTask()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось изменить порядок',
      detail: getErrorMessage(error),
      life: 3500,
    })

    await refreshTask()
  }
}

async function moveSubtask(item: Subtask, direction: -1 | 1) {
  if (!task.value) return

  const ordered = [...task.value.subtasks].sort((a, b) => a.position - b.position)
  const index = ordered.findIndex((subtask) => subtask.id === item.id)
  const targetIndex = index + direction

  if (index < 0 || targetIndex < 0 || targetIndex >= ordered.length) return

  ;[ordered[index], ordered[targetIndex]] = [ordered[targetIndex], ordered[index]]

  await persistSubtaskOrder(ordered)
}

function onSubtaskDragStart(item: Subtask, event: DragEvent) {
  draggedSubtaskId.value = item.id

  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(item.id))
  }
}

async function onSubtaskDrop(target: Subtask) {
  const sourceId = draggedSubtaskId.value
  draggedSubtaskId.value = null

  if (!task.value || sourceId === null || sourceId === target.id) return

  const ordered = [...task.value.subtasks].sort((a, b) => a.position - b.position)
  const from = ordered.findIndex((subtask) => subtask.id === sourceId)
  const to = ordered.findIndex((subtask) => subtask.id === target.id)

  if (from < 0 || to < 0) return

  const [moved] = ordered.splice(from, 1)
  ordered.splice(to, 0, moved)

  await persistSubtaskOrder(ordered)
}

async function addDependency() {
  if (!task.value || dependencyTaskId.value === null) return

  try {
    await api.post(`/tasks/${task.value.id}/dependencies/${dependencyTaskId.value}`)
    dependencyTaskId.value = null
    await loadDependencies()

    toast.add({
      severity: 'success',
      summary: 'Зависимость добавлена',
      life: 1800,
    })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось добавить зависимость',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function removeDependency(dependsOnId: number) {
  if (!task.value) return

  try {
    await api.delete(`/tasks/${task.value.id}/dependencies/${dependsOnId}`)
    await loadDependencies()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось удалить зависимость',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function deleteTask() {
  if (!task.value || !window.confirm('Удалить задачу без возможности восстановления?')) {
    return
  }

  try {
    const workspaceId = task.value.workspace_id
    await api.delete(`/tasks/${task.value.id}`)
    await router.push(`/workspaces/${workspaceId}`)
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось удалить задачу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function completeTask() {
  if (!task.value) return

  try {
    await api.post(`/tasks/${task.value.id}/complete`)
    await refreshTask()
    await auth.loadMe()

    toast.add({
      severity: 'success',
      summary: 'Задача завершена',
      life: 1800,
    })
  } catch (error) {
    toast.add({
      severity: 'warn',
      summary: 'Пока нельзя завершить задачу',
      detail: getErrorMessage(error),
      life: 4000,
    })
  }
}

async function reopenTask() {
  if (!task.value) return

  try {
    await api.post(`/tasks/${task.value.id}/reopen`)
    await refreshTask()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось возобновить задачу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function loadHistory() {
  if (!task.value) return

  try {
    const { data } = await api.get(`/tasks/${task.value.id}/time-entries`)
    timeEntries.value = data
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить историю времени',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function loadDependencies() {
  if (!task.value) return

  try {
    const { data } = await api.get(`/tasks/${task.value.id}/dependencies`)
    dependencies.value = data
    dependenciesVisible.value = true
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить зависимости',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

function formatDuration(seconds: number) {
  const mins = Math.floor(seconds / 60)
  const hours = Math.floor(mins / 60)

  return hours ? `${hours} ч ${mins % 60} мин` : `${mins} мин`
}

function formatDateTime(value: string) {
  return new Date(value).toLocaleString('ru-RU', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

watch(
  () => route.params.taskId,
  async () => {
    task.value = null
    timeEntries.value = []
    dependencies.value = null

    await loadTask()
    await loadHistory()
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="loading" class="loading-state full-loading">
    <i class="pi pi-spin pi-spinner" />
    Загружаем задачу...
  </div>

  <div v-else-if="task" class="task-page">
    <header class="task-page-header">
      <div class="breadcrumbs">
        <button @click="router.push(`/workspaces/${task.workspace_id}`)">
          {{ task.workspace_name || 'Рабочее пространство' }}
        </button>
        <i class="pi pi-chevron-right" />
        <button @click="router.push(`/workspaces/${task.workspace_id}`)">
          {{ task.section_name || 'Раздел' }}
        </button>
        <i class="pi pi-chevron-right" />
        <span>Задача #{{ task.id }}</span>
      </div>

      <div class="task-page-header-actions">
        <Button
          v-if="canEditTask"
          icon="pi pi-pencil"
          label="Редактировать"
          severity="secondary"
          outlined
          @click="openEdit"
        />
        <Button
          v-if="canDeleteTask"
          icon="pi pi-trash"
          label="Удалить"
          severity="danger"
          text
          @click="deleteTask"
        />
        <Button
          icon="pi pi-arrow-left"
          label="Назад"
          severity="secondary"
          text
          @click="router.back()"
        />
      </div>
    </header>

    <div class="task-detail-grid">
      <main class="task-detail-main">
        <!-- Заголовок и атрибуты -->
        <section class="task-title-block">
          <div class="task-title-row">
            <span
              class="priority-large-dot"
              :class="`priority-${task.system_priority}`"
            />
            <h1>{{ task.title }}</h1>
            <span v-if="task.completed" class="completed-pill">
              <i class="pi pi-check" />
              Завершена
            </span>
          </div>

          <div class="task-attributes">
            <span
              class="system-priority-label"
              :class="`text-${task.system_priority}`"
            >
              Системный приоритет:
              {{
                task.system_priority === 'red'
                  ? 'Высокий'
                  : task.system_priority === 'yellow'
                    ? 'Средний'
                    : 'Низкий'
              }}
            </span>
            <span class="attribute-divider" />
            <span>
              Пользовательский:
              <b>
                {{
                  task.user_priority === 'high'
                    ? 'Высокий'
                    : task.user_priority === 'medium'
                      ? 'Средний'
                      : 'Низкий'
                }}
              </b>
            </span>
            <button class="inline-link" @click="loadDependencies">
              {{
                dependencies
                  ? dependencies.depends_on.length + dependencies.depended_by.length
                  : 'Проверить зависимости'
              }}
              <i class="pi pi-share-alt" />
            </button>
          </div>
        </section>

        <!-- Подзадачи -->
        <section class="subtasks-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">ПЛАН ДЕЙСТВИЙ</span>
              <h2>
                Подзадачи
                <span class="section-counter">
                  {{ task.completed_subtasks }}/{{ task.total_subtasks }}
                </span>
              </h2>
            </div>
            <span class="subtask-percent">{{ progress }}%</span>
          </div>

          <div class="wide-progress">
            <span :style="{ width: `${progress}%` }" />
          </div>

          <div class="subtask-list">
            <div
              v-for="(item, index) in task.subtasks"
              :key="item.id"
              class="subtask-row"
              :class="{ done: item.completed, dragging: draggedSubtaskId === item.id }"
              :draggable="canEditTask"
              @dragstart="canEditTask && onSubtaskDragStart(item, $event)"
              @dragend="draggedSubtaskId = null"
              @dragover.prevent
              @drop.prevent="onSubtaskDrop(item)"
            >
              <Checkbox
                :model-value="item.completed"
                :disabled="task.completed || !canEditTask"
                binary
                @update:model-value="(value) => toggleSubtask(item, Boolean(value))"
              />
              <span class="subtask-name">{{ item.title }}</span>
              <span class="subtask-estimate">
                {{ item.estimated_minutes ? `${item.estimated_minutes} мин` : '—' }}
              </span>

              <div v-if="canEditTask" class="subtask-order">
                <button
                  :disabled="task.completed || index === 0"
                  title="Выше"
                  @click="moveSubtask(item, -1)"
                >
                  <i class="pi pi-chevron-up" />
                </button>
                <button
                  :disabled="task.completed || index === task.subtasks.length - 1"
                  title="Ниже"
                  @click="moveSubtask(item, 1)"
                >
                  <i class="pi pi-chevron-down" />
                </button>
                <button
                  :disabled="task.completed"
                  title="Редактировать"
                  @click="openSubtaskEdit(item)"
                >
                  <i class="pi pi-pencil" />
                </button>
                <button
                  :disabled="task.completed"
                  title="Удалить"
                  @click="deleteSubtask(item)"
                >
                  <i class="pi pi-trash" />
                </button>
              </div>
            </div>

            <div v-if="!task.subtasks.length" class="subtask-empty">
              Разбейте большую задачу на небольшие выполнимые шаги.
            </div>
          </div>

          <form
            v-if="canEditTask"
            class="add-subtask-row"
            @submit.prevent="addSubtask"
          >
            <InputText v-model="subtaskTitle" placeholder="Добавить подзадачу..." />
            <InputNumber
              v-model="subtaskMinutes"
              :min="0"
              :max="100000"
              placeholder="Мин"
              suffix=" мин"
            />
            <Button
              icon="pi pi-plus"
              aria-label="Добавить подзадачу"
              type="submit"
              :disabled="task.completed || !subtaskTitle.trim()"
            />
          </form>
        </section>

        <!-- Описание -->
        <section class="description-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">КОНТЕКСТ И МАТЕРИАЛЫ</span>
              <h2>Описание</h2>
            </div>
            <Button
              v-if="canEditTask"
              icon="pi pi-pencil"
              label="Изменить"
              text
              severity="secondary"
              @click="openEdit"
            />
          </div>

          <div
            v-if="task.description_md"
            class="markdown-content"
            v-html="htmlDescription"
          />
          <p v-else class="empty-description">
            Здесь пока нет описания. Добавьте детали, критерии готовности или ссылки.
          </p>
        </section>

        <!-- История работы -->
        <section class="history-section">
          <div class="section-heading">
            <div>
              <span class="eyebrow">ФАКТИЧЕСКИЕ ЗАТРАТЫ</span>
              <h2>История работы</h2>
            </div>
            <strong class="history-total">
              {{ formatDuration(task.spent_seconds) }}
            </strong>
          </div>

          <div v-if="timeEntries.length" class="history-list">
            <div
              v-for="entry in timeEntries"
              :key="entry.id"
              class="history-row"
            >
              <span class="history-dot" />
              <div>
                <strong>{{ formatDuration(entry.duration_seconds) }}</strong>
                <strong>{{ entry.user.display_name }}</strong>
                <small>
                  {{ formatDateTime(entry.started_at) }} — {{ formatDateTime(entry.ended_at) }}
                </small>
              </div>
              <span class="history-source">
                {{ entry.source === 'manual' ? 'Вручную' : 'Таймер' }}
              </span>
            </div>
          </div>
          <p v-else class="empty-description">
            Записей пока нет. Запустите таймер, чтобы зафиксировать первую сессию.
          </p>
        </section>
      </main>

      <!-- Сайдбар -->
      <aside class="task-detail-aside">
        <section class="task-metrics-card">
          <span class="eyebrow">ОЦЕНКА И СТАТУС</span>

          <div class="metric-line">
            <span><i class="pi pi-clock" /> Затрачено</span>
            <strong>{{ formatDuration(task.spent_seconds) }}</strong>
          </div>
          <div class="metric-line">
            <span><i class="pi pi-hourglass" /> План пользователя</span>
            <strong>{{ formatDuration(task.estimated_minutes * 60) }}</strong>
          </div>
          <div class="metric-line">
            <span><i class="pi pi-chart-line" /> Расчётное время</span>
            <strong>{{ formatDuration(task.calculated_minutes * 60) }}</strong>
          </div>
          <div class="metric-line">
            <span><i class="pi pi-bolt" /> Сложность</span>
            <strong>{{ task.complexity }} / 5</strong>
          </div>
          <div class="metric-line">
            <span><i class="pi pi-calendar" /> Дедлайн</span>
            <strong>
              {{
                task.deadline
                  ? new Date(`${task.deadline}T00:00:00`).toLocaleDateString('ru-RU')
                  : 'Не задан'
              }}
            </strong>
          </div>
          <div class="metric-line">
            <span><i class="pi pi-flag" /> Приоритет</span>
            <strong>{{ task.system_priority.toUpperCase() }}</strong>
          </div>

          <Button
            v-if="!task.completed && canCompleteTask"
            label="Завершить задачу"
            icon="pi pi-check"
            class="complete-task-button"
            @click="completeTask"
          />
          <Button
            v-else-if="task.completed && canEditTask"
            label="Возобновить задачу"
            icon="pi pi-refresh"
            severity="secondary"
            outlined
            class="complete-task-button"
            @click="reopenTask"
          />
        </section>

        <TimerPanel
          v-if="canEditTask"
          :task-id="task.id"
          :subtasks="task.subtasks"
          @updated="refreshTask(); loadHistory()"
        />

        <section class="task-tags-card">
          <span class="eyebrow">ТЕГИ</span>
          <div class="tag-list">
            <span
              v-for="tag in task.tags"
              :key="tag.id"
              class="tiny-tag"
              :style="{ '--tag-color': tag.color }"
            >
              {{ tag.name }}
            </span>
            <span v-if="!task.tags.length" class="empty-tag">Нет тегов</span>
          </div>
        </section>
      </aside>
    </div>

    <!-- Диалог редактирования задачи -->
    <Dialog
      v-model:visible="editVisible"
      modal
      header="Редактировать задачу"
      :style="{ width: 'min(620px, 94vw)' }"
    >
      <form class="form-stack" @submit.prevent="saveEdit">
        <label>
          Название
          <InputText v-model="draft.title" required />
        </label>

        <label>
          Описание (Markdown)
          <Textarea v-model="draft.description_md" rows="7" auto-resize />
        </label>

        <div class="form-grid">
          <label>
            Приоритет
            <Select
              v-model="draft.user_priority"
              :options="[
                { label: 'Высокий', value: 'high' },
                { label: 'Средний', value: 'medium' },
                { label: 'Низкий',  value: 'low'    },
              ]"
              option-label="label"
              option-value="value"
            />
          </label>

          <label>
            Сложность
            <Select
              v-model="draft.complexity"
              :options="[1, 2, 3, 4, 5].map(v => ({ label: `${v} / 5`, value: v }))"
              option-label="label"
              option-value="value"
            />
          </label>
        </div>

        <div class="form-grid">
          <label>
            Планируемое время (мин)
            <InputNumber v-model="draft.estimated_minutes" :min="0" show-buttons />
          </label>

          <label>
            Дедлайн
            <DatePicker
              v-model="draft.deadline"
              date-format="dd.mm.yy"
              show-icon
              icon-display="input"
            />
          </label>
        </div>

        <div class="form-grid">
          <label>
            Куратор
            <Select
              v-model="draft.curator_id"
              :options="workspaceMembers"
              option-label="display_name"
              option-value="id"
              placeholder="Не назначен"
              show-clear
            />
          </label>

          <label>
            Исполнитель
            <Select
              v-model="draft.assignee_id"
              :options="workspaceMembers"
              option-label="display_name"
              option-value="id"
              placeholder="Не назначен"
              show-clear
            />
          </label>
        </div>

        <label>
          Теги
          <MultiSelect
            v-model="draft.tag_ids"
            :options="workspaceTags"
            option-label="name"
            option-value="id"
            display="chip"
            placeholder="Выберите теги"
          />
        </label>

        <div class="form-footer">
          <Button
            label="Отмена"
            severity="secondary"
            text
            type="button"
            @click="editVisible = false"
          />
          <Button label="Сохранить" type="submit" :loading="editBusy" />
        </div>
      </form>
    </Dialog>

    <!-- Диалог редактирования подзадачи -->
    <Dialog
      v-model:visible="subtaskEditVisible"
      modal
      header="Изменить подзадачу"
      :style="{ width: 'min(440px, 94vw)' }"
    >
      <form class="form-stack" @submit.prevent="saveSubtaskEdit">
        <label>
          Название
          <InputText v-model="editingSubtaskTitle" required />
        </label>

        <label>
          Запланированное время (мин)
          <InputNumber
            v-model="editingSubtaskMinutes"
            :min="0"
            :max="100000"
            show-buttons
          />
        </label>

        <div class="form-footer">
          <Button
            label="Отмена"
            severity="secondary"
            text
            type="button"
            @click="subtaskEditVisible = false"
          />
          <Button label="Сохранить" type="submit" />
        </div>
      </form>
    </Dialog>

    <!-- Диалог зависимостей -->
    <Dialog
      v-model:visible="dependenciesVisible"
      modal
      header="Зависимости задачи"
      :style="{ width: 'min(520px, 94vw)' }"
    >
      <div class="dependency-groups">
        <div>
          <h3>Эта задача зависит от</h3>
          <div v-if="dependencies?.depends_on.length" class="dependency-list">
            <div
              v-for="item in dependencies.depends_on"
              :key="item.id"
              class="dependency-item"
            >
              <i :class="item.completed ? 'pi pi-check-circle' : 'pi pi-circle'" />
              {{ item.title }} <span>#{{ item.id }}</span>
              <button
                v-if="canEditTask"
                class="dependency-remove"
                title="Удалить зависимость"
                @click="removeDependency(item.id)"
              >
                <i class="pi pi-times" />
              </button>
            </div>
          </div>
          <p v-else class="muted-text">Нет зависимостей.</p>
        </div>

        <div>
          <h3>От этой задачи зависят</h3>
          <div v-if="dependencies?.depended_by.length" class="dependency-list">
            <div
              v-for="item in dependencies.depended_by"
              :key="item.id"
              class="dependency-item"
            >
              <i :class="item.completed ? 'pi pi-check-circle' : 'pi pi-circle'" />
              {{ item.title }} <span>#{{ item.id }}</span>
            </div>
          </div>
          <p v-else class="muted-text">Другие задачи не зависят от этой.</p>
        </div>

        <div v-if="canEditTask" class="dependency-add-row">
          <Select
            v-model="dependencyTaskId"
            :options="dependencyCandidates"
            option-label="title"
            option-value="id"
            placeholder="Выберите задачу, от которой зависит эта"
            filter
            show-clear
          />
          <Button
            label="Добавить"
            icon="pi pi-plus"
            :disabled="dependencyTaskId === null"
            @click="addDependency"
          />
        </div>
      </div>
    </Dialog>
  </div>
</template>