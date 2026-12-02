<script setup lang="ts">
import { computed } from 'vue'
import type { Task } from '@/types'

const props = defineProps<{ task: Task }>()

const emit = defineEmits<{ open: [task: Task] }>()

const progress = computed(() =>
  props.task.total_subtasks
    ? Math.round((props.task.completed_subtasks / props.task.total_subtasks) * 100)
    : props.task.completed
      ? 100
      : 0,
)

const spent = computed(() => formatDuration(props.task.spent_seconds))
const planned = computed(() => formatDuration(props.task.estimated_minutes * 60))

function formatDuration(value: number) {
  const mins = Math.floor(value / 60)
  const hours = Math.floor(mins / 60)
  return hours ? `${hours}ч ${mins % 60}м` : `${mins}м`
}
</script>

<template>
  <article
    class="task-card"
    :class="[`priority-${task.system_priority}`, { done: task.completed }]"
    @click="emit('open', task)"
  >
    <span
      class="task-priority-dot"
      :title="`Системный приоритет: ${task.system_priority}`"
    />

    <div class="task-card-main">
      <div class="task-card-title-row">
        <strong>{{ task.title }}</strong>

        <span v-if="task.deadline" class="task-deadline">
          <i class="pi pi-calendar" />
          {{
            new Date(`${task.deadline}T00:00:00`).toLocaleDateString('ru-RU', {
              day: 'numeric',
              month: 'short',
            })
          }}
        </span>
      </div>

      <div v-if="task.workspace_name" class="task-context-line">
        <span>{{ task.workspace_name }}</span>
        <i class="pi pi-angle-right" />
        <span>{{ task.section_name }}</span>
      </div>

      <div class="task-card-progress" :aria-label="`Выполнено ${progress}%`">
        <span
          v-for="n in Math.max(task.total_subtasks, 1)"
          :key="n"
          :class="{ filled: n <= task.completed_subtasks || task.completed }"
        />
      </div>
    </div>

    <div class="task-card-meta">
      <span
        v-for="tag in task.tags.slice(0, 2)"
        :key="tag.id"
        class="tiny-tag"
        :style="{ '--tag-color': tag.color }"
      >
        {{ tag.name }}
      </span>

      <span v-if="task.tags.length > 2" class="tiny-tag muted">
        +{{ task.tags.length - 2 }}
      </span>

      <span class="meta-priority">
        {{
          task.user_priority === 'high'
            ? 'Высокий'
            : task.user_priority === 'medium'
              ? 'Средний'
              : 'Низкий'
        }}
      </span>

      <span class="meta-complexity">Сл. {{ task.complexity }}/5</span>

      <span class="meta-time">
        <i class="pi pi-clock" />
        {{ spent }} / {{ planned }}
      </span>
    </div>
  </article>
</template>