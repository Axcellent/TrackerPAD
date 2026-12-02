<script setup lang="ts">
import { reactive, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import IconPicker from '@/components/IconPicker.vue'
import { api, getErrorMessage } from '@/api/http'
import type { Section } from '@/types'

const props = defineProps<{
  visible: boolean
  section: Section | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  saved: [section: Section]
  deleted: [sectionId: number]
}>()

const toast = useToast()
const draft = reactive({ name: '', icon: 'folder', color: '#7378df' })
const busy = reactive({ save: false, remove: false })
const confirmDelete = reactive({ visible: false })

watch(
  () => [props.visible, props.section?.id] as const,
  ([visible]) => {
    if (visible && props.section) {
      draft.name = props.section.name
      draft.icon = props.section.icon || 'folder'
      draft.color = props.section.color || '#7378df'
      confirmDelete.visible = false
    }
  },
)

function close() {
  emit('update:visible', false)
}

async function save() {
  if (!props.section || !draft.name.trim()) return

  busy.save = true

  try {
    const { data } = await api.patch<Section>(
      `/sections/${props.section.id}`,
      {
        name: draft.name.trim(),
        icon: draft.icon,
        color: draft.color,
      },
    )

    emit('saved', data)
    toast.add({ severity: 'success', summary: 'Раздел обновлён', life: 1800 })
    close()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось сохранить раздел',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busy.save = false
  }
}

async function removeSection() {
  if (!props.section) return

  busy.remove = true

  try {
    await api.delete(`/sections/${props.section.id}`)

    emit('deleted', props.section.id)
    toast.add({ severity: 'success', summary: 'Раздел удалён', life: 1800 })
    close()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось удалить раздел',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busy.remove = false
    confirmDelete.visible = false
  }
}
</script>

<template>
  <Dialog
    :visible="visible"
    modal
    header="Настройки раздела"
    :style="{ width: 'min(520px, 94vw)' }"
    @update:visible="emit('update:visible', $event)"
  >
    <form class="management-form" @submit.prevent="save">
      <label class="management-field">
        <span>Название раздела</span>
        <InputText v-model="draft.name" maxlength="120" required autofocus />
      </label>

      <IconPicker v-model="draft.icon" v-model:color="draft.color" />

      <div class="management-footer">
        <div class="management-danger-area">
          <Button
            v-if="!confirmDelete.visible"
            type="button"
            label="Удалить раздел"
            icon="pi pi-trash"
            severity="danger"
            text
            :disabled="busy.save"
            @click="confirmDelete.visible = true"
          />

          <template v-else>
            <span class="management-confirm-text">
              Удалить раздел и находящиеся в нём задачи?
            </span>
            <Button
              type="button"
              label="Да, удалить"
              severity="danger"
              size="small"
              :loading="busy.remove"
              @click="removeSection"
            />
            <Button
              type="button"
              label="Отмена"
              severity="secondary"
              text
              size="small"
              @click="confirmDelete.visible = false"
            />
          </template>
        </div>

        <div class="management-actions">
          <Button
            type="button"
            label="Отмена"
            severity="secondary"
            text
            @click="close"
          />
          <Button
            type="submit"
            label="Сохранить"
            :loading="busy.save"
            :disabled="!draft.name.trim() || busy.remove"
          />
        </div>
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.management-form {
  display: flex;
  flex-direction: column;
  gap: 17px;
}

.management-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  color: var(--text-muted);
  font-size: 11px;
  font-weight: 600;
}

.management-field :deep(.p-inputtext) {
  width: 100%;
}

.management-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 8px;
  border-top: 1px solid var(--border);
}

.management-danger-area,
.management-actions {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
}

.management-confirm-text {
  color: var(--text-muted);
  font-size: 10px;
  max-width: 170px;
}
</style>