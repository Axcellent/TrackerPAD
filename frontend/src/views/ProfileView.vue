<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import FullCalendar from '@fullcalendar/vue3'
import dayGridPlugin from '@fullcalendar/daygrid'
import interactionPlugin from '@fullcalendar/interaction'
import ruLocale from '@fullcalendar/core/locales/ru'
import Button from 'primevue/button'
import { api, getErrorMessage } from '@/api/http'
import { useToast } from 'primevue/usetoast'

interface DayRecord {
  date: string
  seconds: number
}

interface MonthData {
  year: number
  month: number
  days: DayRecord[]
  total_seconds: number
}

interface DayTask {
  task_id: number
  title: string
  today_seconds: number
  estimated_minutes: number
  task_spent_seconds: number
  section_name: string
  section_color: string
  workspace_name: string
  completion_percent_before_today: number
  completion_percent_today: number
  completion_percent_total: number
}

interface DayData {
  date: string
  tasks: DayTask[]
  total_seconds: number
}

const toast = useToast()
const currentMonth = ref(new Date())
const selectedDate = ref(dateString(new Date()))
const monthData = ref<MonthData | null>(null)
const dayData = ref<DayData | null>(null)
const loading = ref(false)

const dayMap = computed(
  () =>
    new Map(
      (monthData.value?.days || []).map((item) => [item.date, item.seconds]),
    ),
)

const calendarEvents = computed(() =>
  (monthData.value?.days || []).map((item) => ({
    title: formatDuration(item.seconds),
    date: item.date,
    allDay: true,
    classNames: ['workday-event'],
  })),
)

const calendarOptions = computed(() => ({
  plugins: [dayGridPlugin, interactionPlugin],
  initialView: 'dayGridMonth',
  locale: ruLocale,
  headerToolbar: {
    left: 'prev,next today',
    center: 'title',
    right: '',
  },
  height: 'auto',
  fixedWeekCount: false,
  dateClick: (info: { dateStr: string }) => {
    selectedDate.value = info.dateStr
    void loadDay(info.dateStr)
  },
  datesSet: (info: { view: { currentStart: Date } }) => {
    currentMonth.value = info.view.currentStart
    void loadMonth(info.view.currentStart)
  },
  events: calendarEvents.value,
  eventDisplay: 'block',
  dayMaxEvents: 2,
  dayCellClassNames: (arg: { date: Date }) =>
    dateString(arg.date) === selectedDate.value ? ['selected-day-cell'] : [],
}))

const donutStyle = computed(() => {
  const tasks = dayData.value?.tasks || []
  const total = tasks.reduce((sum, task) => sum + task.today_seconds, 0)

  if (!total) {
    return { background: 'conic-gradient(var(--surface-soft) 0deg 360deg)' }
  }

  let cursor = 0
  const parts = tasks.map((task) => {
    const start = cursor
    cursor += (task.today_seconds / total) * 360
    return `${task.section_color || '#718096'} ${start}deg ${cursor}deg`
  })

  return { background: `conic-gradient(${parts.join(',')})` }
})

function dateString(date: Date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function formatDuration(seconds: number) {
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)
  return hours ? `${hours}ч ${minutes % 60}м` : `${minutes}м`
}

async function loadMonth(date = currentMonth.value) {
  loading.value = true

  try {
    const { data } = await api.get<MonthData>('/analytics/month', {
      params: {
        year: date.getFullYear(),
        month: date.getMonth() + 1,
      },
    })
    monthData.value = data
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить календарь',
      detail: getErrorMessage(error),
      life: 3500,
    })
  } finally {
    loading.value = false
  }
}

async function loadDay(day: string) {
  try {
    const { data } = await api.get<DayData>('/analytics/day', {
      params: { day },
    })
    dayData.value = data
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить аналитику дня',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

function onDatesSet(start: Date) {
  currentMonth.value = start
  void loadMonth(start)
}

watch(calendarEvents, () => {
  /* FullCalendar receives updated events through the computed options object. */
})

onMounted(async () => {
  await loadMonth()
  await loadDay(selectedDate.value)
})
</script>

<template>
  <div class="profile-page">
    <header class="page-heading">
      <div>
        <span class="eyebrow">PERSONAL INSIGHTS</span>
        <h1>Мой профиль</h1>
        <p>История фокуса и распределение времени.</p>
      </div>

      <div class="profile-total">
        <span class="eyebrow">ЗА ВЫБРАННЫЙ МЕСЯЦ</span>
        <strong>{{ formatDuration(monthData?.total_seconds || 0) }}</strong>
      </div>
    </header>

    <section class="profile-row profile-row-calendar">
      <div class="profile-panel calendar-panel">
        <div class="panel-heading">
          <div>
            <span class="eyebrow">АКТИВНОСТЬ</span>
            <h2>Календарь работы</h2>
          </div>
          <span class="panel-note">Нажмите на день</span>
        </div>

        <FullCalendar :options="calendarOptions" />
      </div>

      <div class="profile-panel day-breakdown">
        <div class="panel-heading">
          <div>
            <span class="eyebrow">{{ selectedDate }}</span>
            <h2>Распределение дня</h2>
          </div>
          <strong class="day-total">
            {{ formatDuration(dayData?.total_seconds || 0) }}
          </strong>
        </div>

        <div v-if="dayData?.tasks.length" class="day-task-list">
          <div
            v-for="item in dayData.tasks"
            :key="item.task_id"
            class="day-task"
          >
            <div class="day-task-top">
              <span
                class="task-color"
                :style="{ background: item.section_color }"
              />
              <strong>{{ item.title }}</strong>
              <span>{{ formatDuration(item.today_seconds) }}</span>
            </div>

            <div class="day-task-track">
              <span
                :style="{
                  width: `${
                    dayData.total_seconds
                      ? (item.today_seconds / dayData.total_seconds) * 100
                      : 0
                  }%`,
                  background: item.section_color,
                }"
              />
            </div>

            <small>{{ item.workspace_name }} · {{ item.section_name }}</small>
          </div>
        </div>

        <div v-else class="empty-analytics">
          <i class="pi pi-calendar-clock" />
          <p>В этот день записей о работе нет.</p>
        </div>
      </div>
    </section>

    <section class="profile-row profile-row-insights">
      <div class="profile-panel donut-panel">
        <div class="panel-heading">
          <div>
            <span class="eyebrow">ВИЗУАЛИЗАЦИЯ</span>
            <h2>Куда ушло время</h2>
          </div>
        </div>

        <div v-if="dayData?.tasks.length" class="donut-layout">
          <div class="donut-chart" :style="donutStyle">
            <div class="donut-hole">
              <strong>{{ formatDuration(dayData?.total_seconds || 0) }}</strong>
              <span>всего</span>
            </div>
          </div>

          <div class="donut-legend">
            <div v-for="item in dayData.tasks" :key="item.task_id">
              <span
                class="legend-color"
                :style="{ background: item.section_color }"
              />
              <span>{{ item.title }}</span>
              <strong>
                {{ Math.round((item.today_seconds / dayData.total_seconds) * 100) }}%
              </strong>
            </div>
          </div>
        </div>

        <div v-else class="empty-analytics">
          <i class="pi pi-chart-pie" />
          <p>Диаграмма появится после первой сессии работы.</p>
        </div>
      </div>

      <div class="profile-panel progress-panel">
        <div class="panel-heading">
          <div>
            <span class="eyebrow">ПРОГРЕСС</span>
            <h2>Вклад сегодняшнего дня</h2>
          </div>
        </div>

        <div v-if="dayData?.tasks.length" class="progress-task-list">
          <div
            v-for="item in dayData.tasks"
            :key="item.task_id"
            class="progress-task"
          >
            <div class="progress-task-heading">
              <strong>{{ item.title }}</strong>
              <span>{{ item.completion_percent_total }}% выполнено</span>
            </div>

            <div class="stacked-progress">
              <span
                class="before-today"
                :style="{ width: `${item.completion_percent_before_today}%` }"
              />
              <span
                class="today-growth"
                :style="{ width: `${item.completion_percent_today}%` }"
              />
            </div>

            <div class="progress-task-foot">
              <small>Время сегодня: {{ formatDuration(item.today_seconds) }}</small>
              <small>Всего: {{ formatDuration(item.task_spent_seconds) }}</small>
            </div>
          </div>

          <div class="progress-legend">
            <span><i class="before-dot" /> До выбранного дня</span>
            <span><i class="today-dot" /> За выбранный день</span>
          </div>
        </div>

        <div v-else class="empty-analytics">
          <i class="pi pi-chart-bar" />
          <p>Здесь появится динамика работы над задачами.</p>
        </div>
      </div>
    </section>
  </div>
</template>