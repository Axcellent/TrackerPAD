<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import Select from 'primevue/select'
import DatePicker from 'primevue/datepicker'
import InputNumber from 'primevue/inputnumber'
import MultiSelect from 'primevue/multiselect'
import TaskCard from '@/components/TaskCard.vue'
import IconPicker from '@/components/IconPicker.vue'
import WorkspaceEditDialog from '@/components/WorkspaceEditDialog.vue'
import SectionEditDialog from '@/components/SectionEditDialog.vue'
import WorkspaceMembersDialog from '@/components/WorkspaceMembersDialog.vue'
import { primeIconClass } from '@/utils/iconCatalog'
import { api, getErrorMessage } from '@/api/http'
import { useWorkspaceStore } from '@/stores/workspaces'
import type { Task, Workspace, Section, Tag } from '@/types'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const store = useWorkspaceStore()

const tasks = ref<Task[]>([])
const loading = ref(false)
const priorityFilter = ref<'all' | 'red' | 'yellow' | 'green'>('all')
const search = ref('')
const showCompleted = ref(false)
const filtersVisible = ref(false)
const draggedTaskId = ref<number | null>(null)

const advancedFilters = ref({
  deadlineFrom: null as Date | null,
  deadlineTo: null as Date | null,
  complexityMin: 1,
  complexityMax: 5,
  includeTagIds: [] as number[],
  excludeTagIds: [] as number[],
})

const showMore = ref(false)
const createTaskVisible = ref(false)
const createSectionVisible = ref(false)
const createWorkspaceVisible = ref(false)
const workspaceEditVisible = ref(false)
const sectionEditVisible = ref(false)
const membersVisible = ref(false)
const sectionBeingEdited = ref<Section | null>(null)
const inviteVisible = ref(false)
const tagCreateVisible = ref(false)
const tagName = ref('')
const workspaceMembers = ref<
  { id: number; display_name: string; email: string; role: string }[]
>([])
const workspaceTags = ref<Tag[]>([])
const inviteLink = ref('')
const taskBusy = ref(false)
const sectionName = ref('')
const sectionIcon = ref('folder')
const sectionColor = ref('#7378df')
const workspaceName = ref('')
const workspaceIcon = ref('layers')
const workspaceColor = ref('#7378df')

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

const isPad = computed(() => route.meta.pad === true)
const workspaceId = computed(() =>
  isPad.value ? (store.currentWorkspace?.id ?? null) : Number(route.params.workspaceId),
)
const currentWorkspace = computed(
  () => store.workspaces.find((w) => w.id === workspaceId.value) || store.currentWorkspace,
)
const currentSection = computed(
  () => store.sections.find((s) => s.id === store.currentSection?.id) || null,
)

const visibleTasks = computed(() => {
  let result = tasks.value

  if (search.value.trim()) {
    result = result.filter((t) =>
      t.title.toLowerCase().includes(search.value.trim().toLowerCase()),
    )
  }

  if (priorityFilter.value !== 'all') {
    result = result.filter((t) => t.system_priority === priorityFilter.value)
  }

  if (!showCompleted.value) {
    result = result.filter((t) => !t.completed)
  }

  return result
})

const taskPreview = computed(() =>
  isPad.value
    ? visibleTasks.value.slice(0, showMore.value ? 200 : 10)
    : visibleTasks.value,
)

async function loadWorkspaceMetadata() {
  if (!workspaceId.value) return

  try {
    const [membersResponse, tagsResponse] = await Promise.all([
      api.get(`/workspaces/${workspaceId.value}/members`),
      api.get<Tag[]>(`/workspaces/${workspaceId.value}/tags`),
    ])

    workspaceMembers.value = membersResponse.data
    workspaceTags.value = tagsResponse.data
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить участников и теги',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function createTag() {
  if (!workspaceId.value || !tagName.value.trim()) return

  try {
    const { data } = await api.post<Tag>(
      `/workspaces/${workspaceId.value}/tags`,
      { name: tagName.value.trim() },
    )

    workspaceTags.value.push(data)
    draft.value.tag_ids.push(data.id)
    tagName.value = ''
    tagCreateVisible.value = false
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось создать тег',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

async function loadTasks() {
  if (!workspaceId.value) {
    tasks.value = []
    return
  }

  loading.value = true

  try {
    if (isPad.value) {
      const { data } = await api.get<Task[]>('/tasks/pad', {
        params: {
          limit: showMore.value ? 200 : 40,
          include_completed: true,
        },
      })
      tasks.value = data
    } else {
      const { data } = await api.get<Task[]>(
        `/workspaces/${workspaceId.value}/tasks`,
        {
          params: {
            section_id: store.currentSection?.id,
            include_completed: true,
            priority: priorityFilter.value === 'all' ? undefined : priorityFilter.value,
            deadline_from: advancedFilters.value.deadlineFrom
              ? dateISO(advancedFilters.value.deadlineFrom)
              : undefined,
            deadline_to: advancedFilters.value.deadlineTo
              ? dateISO(advancedFilters.value.deadlineTo)
              : undefined,
            complexity_min: advancedFilters.value.complexityMin,
            complexity_max: advancedFilters.value.complexityMax,
            include_tag_ids: advancedFilters.value.includeTagIds,
            exclude_tag_ids: advancedFilters.value.excludeTagIds,
          },
          paramsSerializer: {
            serialize: (params) => {
              const query = new URLSearchParams()

              Object.entries(params).forEach(([key, value]) => {
                if (Array.isArray(value)) {
                  value.forEach((item) => query.append(key, String(item)))
                } else if (value !== undefined && value !== null && value !== '') {
                  query.append(key, String(value))
                }
              })

              return query.toString()
            },
          },
        },
      )
      tasks.value = data
    }
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить задачи',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    loading.value = false
  }
}

async function selectWorkspace(workspace: Workspace) {
  await router.push(`/workspaces/${workspace.id}`)
}

async function selectSection(section: Section) {
  store.currentSection = section
  if (isPad.value && currentWorkspace.value) {
    await router.push(`/workspaces/${currentWorkspace.value.id}`)
  }
}

function openTask(task: Task) {
  router.push(`/tasks/${task.id}`)
}

async function dropTask(target: Task) {
  const sourceId = draggedTaskId.value
  draggedTaskId.value = null

  if (!sourceId || sourceId === target.id || isPad.value) return

  const active = tasks.value
    .filter((item) => !item.completed)
    .sort((a, b) => a.position - b.position)
  const from = active.findIndex((item) => item.id === sourceId)
  const to = active.findIndex((item) => item.id === target.id)

  if (from < 0 || to < 0) return

  const [moved] = active.splice(from, 1)
  active.splice(to, 0, moved)
  active.forEach((item, index) => {
    item.position = index
  })

  try {
    for (const [index, item] of active.entries()) {
      await api.patch(`/tasks/${item.id}`, { position: index })
    }
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось сохранить порядок',
      detail: getErrorMessage(error),
      life: 3500,
    })
    await loadTasks()
  }
}

async function applyAdvancedFilters() {
  filtersVisible.value = false
  await loadTasks()
}

async function addSection() {
  if (!workspaceId.value || !sectionName.value.trim()) return

  try {
    await api.post(`/workspaces/${workspaceId.value}/sections`, {
      name: sectionName.value.trim(),
      icon: sectionIcon.value,
      color: sectionColor.value,
    })

    sectionName.value = ''
    sectionIcon.value = 'folder'
    sectionColor.value = '#7378df'
    createSectionVisible.value = false
    await store.loadSections(workspaceId.value)

    toast.add({ severity: 'success', summary: 'Раздел создан', life: 1800 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось создать раздел',
      detail: getErrorMessage(error),
      life: 4000,
    })
  }
}

async function addWorkspace() {
  if (!workspaceName.value.trim()) return

  try {
    const { data } = await api.post<Workspace>('/workspaces', {
      name: workspaceName.value.trim(),
      icon: workspaceIcon.value,
      color: workspaceColor.value,
    })

    await store.loadWorkspaces()

    workspaceName.value = ''
    workspaceIcon.value = 'layers'
    workspaceColor.value = '#7378df'
    createWorkspaceVisible.value = false
    await router.push(`/workspaces/${data.id}`)

    toast.add({ severity: 'success', summary: 'Пространство создано', life: 1800 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось создать пространство',
      detail: getErrorMessage(error),
      life: 4000,
    })
  }
}

function openSectionEditor(section: Section) {
  sectionBeingEdited.value = section
  sectionEditVisible.value = true
}

async function handleWorkspaceSaved(updated: Workspace) {
  const index = store.workspaces.findIndex((item) => item.id === updated.id)
  if (index >= 0) {
    store.workspaces[index] = { ...store.workspaces[index], ...updated }
  }
  await store.loadWorkspaces()
}

async function handleWorkspaceDeleted(deletedId: number) {
  await store.loadWorkspaces()

  if (
    currentWorkspace.value?.id === deletedId ||
    Number(route.params.workspaceId) === deletedId
  ) {
    store.currentSection = null
    await router.push('/pad')
  }
}

async function handleSectionSaved(updated: Section) {
  const index = store.sections.findIndex((item) => item.id === updated.id)
  if (index >= 0) {
    store.sections[index] = { ...store.sections[index], ...updated }
  }
  if (store.currentSection?.id === updated.id) {
    store.currentSection = { ...updated }
  }
}

async function handleSectionDeleted(deletedId: number) {
  if (store.currentSection?.id === deletedId) {
    store.currentSection = null
  }
  if (workspaceId.value) {
    await store.loadSections(workspaceId.value)
  }
  await loadTasks()
}

async function addTask() {
  if (!workspaceId.value || !store.currentSection || !draft.value.title.trim()) {
    return
  }

  taskBusy.value = true

  try {
    const { data } = await api.post<Task>(`/workspaces/${workspaceId.value}/tasks`, {
      section_id: store.currentSection.id,
      title: draft.value.title.trim(),
      description_md: draft.value.description_md,
      user_priority: draft.value.user_priority,
      complexity: draft.value.complexity,
      estimated_minutes: draft.value.estimated_minutes,
      deadline: draft.value.deadline ? dateISO(draft.value.deadline) : null,
      curator_id: draft.value.curator_id,
      assignee_id: draft.value.assignee_id,
      tag_ids: draft.value.tag_ids,
    })

    createTaskVisible.value = false
    draft.value = {
      title: '',
      description_md: '',
      user_priority: 'medium',
      complexity: 3,
      estimated_minutes: 60,
      deadline: null,
      curator_id: null,
      assignee_id: null,
      tag_ids: [],
    }

    if (!isPad.value) {
      tasks.value.unshift(data)
    } else {
      await loadTasks()
    }

    toast.add({ severity: 'success', summary: 'Задача создана', life: 1800 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось создать задачу',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    taskBusy.value = false
  }
}

function dateISO(date: Date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

async function createInvite() {
  if (!workspaceId.value) return

  try {
    const { data } = await api.post(`/workspaces/${workspaceId.value}/invites`)
    inviteLink.value = `${location.origin}/join/${data.code}`
    inviteVisible.value = true
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось создать приглашение',
      detail: getErrorMessage(error),
      life: 4000,
    })
  }
}

async function copyInvite() {
  await navigator.clipboard.writeText(inviteLink.value)
  toast.add({ severity: 'success', summary: 'Ссылка скопирована', life: 1600 })
}

async function joinFromQuery() {
  const invite = route.query.invite
  if (typeof invite !== 'string') return

  try {
    await api.post('/workspaces/join', { code: invite })
    await store.loadWorkspaces()
    router.replace('/pad')
    toast.add({
      severity: 'success',
      summary: 'Вы присоединились к пространству',
      life: 2200,
    })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось принять приглашение',
      detail: getErrorMessage(error),
      life: 4000,
    })
  }
}

watch(
  () => route.fullPath,
  async () => {
    try {
      await store.loadWorkspaces()

      if (isPad.value) {
        if (store.currentWorkspace) {
          await store.selectWorkspace(store.currentWorkspace.id)
        }
      } else {
        const id = Number(route.params.workspaceId)
        if (Number.isInteger(id) && id > 0) {
          await store.selectWorkspace(id)
        }
      }

      await loadWorkspaceMetadata()
      await loadTasks()
    } catch (error) {
      toast.add({
        severity: 'error',
        summary: 'Не удалось загрузить пространство',
        detail: getErrorMessage(error),
        life: 4000,
      })
    }
  },
  { immediate: true },
)

watch(
  () => store.currentSection?.id,
  () => {
    if (!isPad.value) void loadTasks()
  },
)

watch(membersVisible, (visible) => {
  if (!visible && workspaceId.value) void loadWorkspaceMetadata()
})

watch(
  () => route.query.invite,
  () => {
    void joinFromQuery()
  },
  { immediate: true },
)
</script>

<template>
  <div class="workspace-layout">
    <aside class="workspace-strip">
      <button
        class="workspace-icon pad-icon"
        :class="{ selected: isPad }"
        title="PAD — все задачи"
        @click="router.push('/pad')"
      >
        <i class="pi pi-inbox" />
      </button>

      <div class="workspace-strip-line" />

      <button
        v-for="workspace in store.workspaces"
        :key="workspace.id"
        class="workspace-icon"
        :class="{ selected: !isPad && currentWorkspace?.id === workspace.id }"
        :title="workspace.name"
        @click="selectWorkspace(workspace)"
      >
        <span :style="{ background: workspace.color }">
          <i :class="primeIconClass(workspace.icon)" />
        </span>
      </button>

      <button
        class="workspace-add"
        title="Новое пространство"
        @click="createWorkspaceVisible = true"
      >
        <i class="pi pi-plus" />
      </button>
    </aside>

    <aside class="section-sidebar">
      <div class="sidebar-top">
        <div class="sidebar-heading">
          <span class="eyebrow">{{ isPad ? 'ОБЗОР' : 'РАБОЧЕЕ ПРОСТРАНСТВО' }}</span>
          <h2>{{ isPad ? 'Мой PAD' : currentWorkspace?.name || 'Пространство' }}</h2>
        </div>

        <div v-if="!isPad && currentWorkspace" class="sidebar-management-actions">
          <button
            v-if="['owner', 'moderator'].includes(currentWorkspace.my_role || '')"
            class="icon-button"
            title="Участники и роли"
            @click="membersVisible = true"
          >
            <i class="pi pi-users" />
          </button>

          <button
            v-if="currentWorkspace.my_role === 'owner'"
            class="icon-button"
            title="Настройки пространства"
            @click="workspaceEditVisible = true"
          >
            <i class="pi pi-cog" />
          </button>

          <button
            v-if="currentWorkspace.my_role === 'owner'"
            class="icon-button"
            title="Пригласить участника"
            @click="createInvite"
          >
            <i class="pi pi-user-plus" />
          </button>
        </div>
      </div>

      <div class="priority-filters">
        <button
          class="priority-filter all"
          :class="{ active: priorityFilter === 'all' }"
          @click="priorityFilter = 'all'; loadTasks()"
        >
          Все
        </button>

        <button
          class="priority-filter red"
          :class="{ active: priorityFilter === 'red' }"
          title="Высокий системный приоритет"
          @click="priorityFilter = 'red'; loadTasks()"
        />

        <button
          class="priority-filter yellow"
          :class="{ active: priorityFilter === 'yellow' }"
          title="Средний системный приоритет"
          @click="priorityFilter = 'yellow'; loadTasks()"
        />

        <button
          class="priority-filter green"
          :class="{ active: priorityFilter === 'green' }"
          title="Низкий системный приоритет"
          @click="priorityFilter = 'green'; loadTasks()"
        />
      </div>

      <div v-if="!isPad" class="section-list-wrap">
        <div class="section-list-label">
          <span>РАЗДЕЛЫ</span>
          <button
            v-if="['owner', 'moderator'].includes(currentWorkspace?.my_role || '')"
            class="tiny-icon"
            title="Добавить раздел"
            @click="createSectionVisible = true"
          >
            <i class="pi pi-plus" />
          </button>
        </div>

        <div
          v-for="section in store.sections"
          :key="section.id"
          :class="{ active: currentSection?.id === section.id }"
        >
          <div class="section-item-row">
            <button
              class="section-item"
              :class="{ active: currentSection?.id === section.id }"
              @click="selectSection(section)"
            >
              <span
                class="section-color-icon"
                :style="{
                  color: section.color,
                  background: `${section.color}18`,
                }"
              >
                <i :class="primeIconClass(section.icon)" />
              </span>
              <span class="section-item-name">{{ section.name }}</span>
              <i class="pi pi-chevron-right section-chevron" />
            </button>

            <button
              v-if="['owner', 'moderator'].includes(currentWorkspace?.my_role || '')"
              class="section-edit-button"
              title="Настройки раздела"
              aria-label="Настройки раздела"
              @click.stop="openSectionEditor(section)"
            >
              <i class="pi pi-ellipsis-h" />
            </button>
          </div>

          <div v-if="currentSection?.id === section.id" class="section-task-names">
            <span class="section-list-label-text">ЗАДАЧИ РАЗДЕЛА</span>
            <button
              v-for="task in tasks
                .filter((t) => t.section_id === currentSection.id)
                .slice(0, 12)"
              :key="task.id"
              @click="openTask(task)"
            >
              {{ task.title }}
            </button>
          </div>
        </div>

        <div v-if="!store.sections.length" class="empty-sidebar">
          Создайте первый раздел, чтобы группировать задачи.
        </div>
      </div>
    </aside>

    <section class="workspace-content">
      <header class="content-header">
        <div>
          <span class="eyebrow">{{ isPad ? 'PAD' : currentSection?.name || 'РАЗДЕЛ' }}</span>
          <h1>{{ isPad ? 'Приоритеты и дела' : currentSection?.name || 'Ваши разделы' }}</h1>
        </div>

        <div class="header-actions">
          <Button
            v-if="!isPad && store.currentSection"
            label="Новая задача"
            icon="pi pi-plus"
            @click="createTaskVisible = true"
          />
          <Button
            v-if="isPad"
            label="Перейти к Life"
            icon="pi pi-arrow-right"
            icon-pos="right"
            severity="secondary"
            outlined
            @click="store.workspaces[0] && selectWorkspace(store.workspaces[0])"
          />
        </div>
      </header>

      <div v-if="isPad || currentSection" class="task-toolbar">
        <label class="search-box">
          <i class="pi pi-search" />
          <input v-model="search" placeholder="Поиск по задачам..." />
        </label>

        <div class="toolbar-right">
          <button class="filter-open-button" @click="filtersVisible = true">
            <i class="pi pi-sliders-h" />
            Фильтры
          </button>

          <label class="completed-toggle">
            <input v-model="showCompleted" type="checkbox" />
            Завершённые
          </label>

          <span class="task-count">{{ visibleTasks.length }} задач</span>
        </div>
      </div>

      <div v-if="loading" class="loading-state">
        <i class="pi pi-spin pi-spinner" />
        Загружаем задачи...
      </div>

      <div v-else-if="taskPreview.length" class="task-list">
        <div v-if="isPad" class="task-group-label">
          <span>АКТУАЛЬНЫЕ ЗАДАЧИ</span>
          <span>{{ taskPreview.filter((t) => !t.completed).length }}</span>
        </div>

        <div
          v-for="task in taskPreview.filter((t) => !t.completed)"
          :key="task.id"
          class="draggable-task"
          :draggable="!isPad"
          @dragstart="draggedTaskId = task.id"
          @dragend="draggedTaskId = null"
          @dragover.prevent
          @drop="dropTask(task)"
        >
          <TaskCard :task="task" @open="openTask" />
        </div>

        <div
          v-if="isPad && taskPreview.some((t) => t.completed)"
          class="task-group-label completed-label"
        >
          <span>ЗАВЕРШЕНО</span>
          <span>{{ taskPreview.filter((t) => t.completed).length }}</span>
        </div>

        <div
          v-for="task in taskPreview.filter((t) => t.completed)"
          :key="task.id"
          class="draggable-task"
        >
          <TaskCard :task="task" @open="openTask" />
        </div>

        <button
          v-if="isPad && !showMore && tasks.length >= 10"
          class="show-more"
          @click="showMore = true; loadTasks()"
        >
          Показать ещё задачи
          <i class="pi pi-chevron-down" />
        </button>
      </div>

      <div v-else class="empty-state">
        <div class="empty-illustration">
          <i class="pi pi-check-square" />
        </div>
        <h3>{{ isPad ? 'Пока всё спокойно' : 'В этом разделе пока нет задач' }}</h3>
        <p>
          {{
            isPad
              ? 'Создайте задачу в одном из рабочих пространств — она появится здесь.'
              : 'Добавьте первую задачу и разбейте её на понятные шаги.'
          }}
        </p>
        <Button
          v-if="!isPad && store.currentSection"
          label="Создать задачу"
          icon="pi pi-plus"
          @click="createTaskVisible = true"
        />
      </div>
    </section>

    <Dialog
      v-model:visible="filtersVisible"
      modal
      header="Фильтры задач"
      :style="{ width: 'min(560px, 94vw)' }"
    >
      <div class="form-stack">
        <div class="form-grid">
          <label>
            Дедлайн от
            <DatePicker
              v-model="advancedFilters.deadlineFrom"
              date-format="dd.mm.yy"
              show-icon
              icon-display="input"
            />
          </label>

          <label>
            Дедлайн до
            <DatePicker
              v-model="advancedFilters.deadlineTo"
              date-format="dd.mm.yy"
              show-icon
              icon-display="input"
            />
          </label>
        </div>

        <div class="form-grid">
          <label>
            Сложность от
            <Select v-model="advancedFilters.complexityMin" :options="[1, 2, 3, 4, 5]" />
          </label>

          <label>
            Сложность до
            <Select v-model="advancedFilters.complexityMax" :options="[1, 2, 3, 4, 5]" />
          </label>
        </div>

        <label>
          Обязательные теги
          <MultiSelect
            v-model="advancedFilters.includeTagIds"
            :options="workspaceTags"
            option-label="name"
            option-value="id"
            display="chip"
            placeholder="Задача должна содержать все выбранные теги"
          />
        </label>

        <label>
          Исключить теги
          <MultiSelect
            v-model="advancedFilters.excludeTagIds"
            :options="workspaceTags"
            option-label="name"
            option-value="id"
            display="chip"
            placeholder="Скрыть задачи с этими тегами"
          />
        </label>

        <div class="form-footer">
          <Button
            label="Сбросить"
            severity="secondary"
            text
            @click="
              advancedFilters = {
                deadlineFrom: null,
                deadlineTo: null,
                complexityMin: 1,
                complexityMax: 5,
                includeTagIds: [],
                excludeTagIds: [],
              };
              applyAdvancedFilters()
            "
          />
          <Button label="Применить" @click="applyAdvancedFilters" />
        </div>
      </div>
    </Dialog>

    <Dialog
      v-model:visible="createTaskVisible"
      modal
      header="Новая задача"
      :style="{ width: 'min(560px, 94vw)' }"
    >
      <form class="form-stack" @submit.prevent="addTask">
        <label>
          Название
          <InputText
            v-model="draft.title"
            placeholder="Например, подготовить лабораторную"
            required
            autofocus
          />
        </label>

        <label>
          Описание (Markdown)
          <Textarea
            v-model="draft.description_md"
            rows="4"
            auto-resize
            placeholder="Контекст, критерии готовности, ссылки..."
          />
        </label>

        <div class="form-grid">
          <label>
            Приоритет
            <Select
              v-model="draft.user_priority"
              :options="[
                { label: 'Высокий', value: 'high' },
                { label: 'Средний', value: 'medium' },
                { label: 'Низкий', value: 'low' },
              ]"
              option-label="label"
              option-value="value"
            />
          </label>

          <label>
            Сложность
            <Select
              v-model="draft.complexity"
              :options="[1, 2, 3, 4, 5].map((value) => ({ label: `${value} / 5`, value }))"
              option-label="label"
              option-value="value"
            />
          </label>
        </div>

        <div class="form-grid">
          <label>
            Планируемое время (мин)
            <InputNumber
              v-model="draft.estimated_minutes"
              :min="0"
              :max="100000"
              show-buttons
            />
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

        <div class="tag-create-row">
          <span>Нет нужного тега?</span>
          <Button
            label="Создать тег"
            icon="pi pi-plus"
            text
            size="small"
            type="button"
            @click="tagCreateVisible = true"
          />
        </div>

        <div class="form-footer">
          <Button
            label="Отмена"
            severity="secondary"
            text
            type="button"
            @click="createTaskVisible = false"
          />
          <Button label="Создать задачу" type="submit" :loading="taskBusy" />
        </div>
      </form>
    </Dialog>

    <Dialog
      v-model:visible="createSectionVisible"
      modal
      header="Новый раздел"
      :style="{ width: 'min(520px, 94vw)' }"
    >
      <form class="form-stack" @submit.prevent="addSection">
        <label>
          Название раздела
          <InputText
            v-model="sectionName"
            placeholder="Например, Kotlin Development"
            required
          />
        </label>

        <IconPicker v-model="sectionIcon" v-model:color="sectionColor" />

        <div class="form-footer">
          <Button
            label="Отмена"
            severity="secondary"
            text
            type="button"
            @click="createSectionVisible = false"
          />
          <Button label="Создать" type="submit" />
        </div>
      </form>
    </Dialog>

    <Dialog
      v-model:visible="createWorkspaceVisible"
      modal
      header="Новое пространство"
      :style="{ width: 'min(520px, 94vw)' }"
    >
      <form class="form-stack" @submit.prevent="addWorkspace">
        <label>
          Название
          <InputText v-model="workspaceName" placeholder="Например, MIT" required />
        </label>

        <IconPicker v-model="workspaceIcon" v-model:color="workspaceColor" />

        <div class="form-footer">
          <Button
            label="Отмена"
            severity="secondary"
            text
            type="button"
            @click="createWorkspaceVisible = false"
          />
          <Button label="Создать" type="submit" />
        </div>
      </form>
    </Dialog>

    <Dialog
      v-model:visible="tagCreateVisible"
      modal
      header="Создать тег"
      :style="{ width: 'min(380px, 94vw)' }"
    >
      <form class="form-stack" @submit.prevent="createTag">
        <label>
          Название тега
          <InputText v-model="tagName" placeholder="Например, срочно" required />
        </label>

        <div class="form-footer">
          <Button
            label="Отмена"
            severity="secondary"
            text
            type="button"
            @click="tagCreateVisible = false"
          />
          <Button label="Создать тег" type="submit" />
        </div>
      </form>
    </Dialog>

    <Dialog
      v-model:visible="inviteVisible"
      modal
      header="Приглашение в пространство"
      :style="{ width: 'min(500px, 94vw)' }"
    >
      <p class="muted-text">
        Ссылка многоразовая. Каждый пользователь, открывший её и зарегистрировавшийся,
        сможет присоединиться к пространству.
      </p>

      <div class="invite-copy">
        <InputText :model-value="inviteLink" readonly />
        <Button icon="pi pi-copy" aria-label="Скопировать" @click="copyInvite" />
      </div>
    </Dialog>

    <WorkspaceEditDialog
      v-model:visible="workspaceEditVisible"
      :workspace="currentWorkspace"
      @saved="handleWorkspaceSaved"
      @deleted="handleWorkspaceDeleted"
    />

    <SectionEditDialog
      v-model:visible="sectionEditVisible"
      :section="sectionBeingEdited"
      @saved="handleSectionSaved"
      @deleted="handleSectionDeleted"
    />

    <WorkspaceMembersDialog
      v-model:visible="membersVisible"
      :workspace="currentWorkspace"
      :sections="store.sections"
    />
  </div>
</template>
