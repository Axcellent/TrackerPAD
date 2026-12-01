<script setup lang="ts">
import { reactive, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import IconPicker from '@/components/IconPicker.vue'
import { api, getErrorMessage } from '@/api/http'
import type { Workspace } from '@/types'

const props = defineProps<{
  visible: boolean
  workspace: Workspace | null
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  saved: [workspace: Workspace]
  deleted: [workspaceId: number]
}>()

const toast = useToast()
const draft = reactive({ name: '', icon: 'layers', color: '#7378df' })
const busy = reactive({ save: false, remove: false })
const confirmDelete = reactive({ visible: false })

watch(
  () => [props.visible, props.workspace?.id] as const,
  ([visible]) => {
    if (visible && props.workspace) {
      draft.name = props.workspace.name
      draft.icon = props.workspace.icon || 'layers'
      draft.color = props.workspace.color || '#7378df'
      confirmDelete.visible = false
    }
  },
)

function close() {
  emit('update:visible', false)
}

async function save() {
  if (!props.workspace || !draft.name.trim()) return

  busy.save = true

  try {
    const { data } = await api.patch<Workspace>(
      `/workspaces/${props.workspace.id}`,
      {
        name: draft.name.trim(),
        icon: draft.icon,
        color: draft.color,
      },
    )

    emit('saved', data)
    toast.add({
      severity: 'success',
      summary: 'Пространство обновлено',
      life: 1800,
    })
    close()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось сохранить пространство',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busy.save = false
  }
}

async function removeWorkspace() {
  if (!props.workspace || props.workspace.is_default) return

  busy.remove = true

  try {
    await api.delete(`/workspaces/${props.workspace.id}`)

    emit('deleted', props.workspace.id)
    toast.add({
      severity: 'success',
      summary: 'Пространство удалено',
      life: 1800,
    })
    close()
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось удалить пространство',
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
    header="Настройки рабочего пространства"
    :style="{ width: 'min(520px, 94vw)' }"
    @update:visible="emit('update:visible', $event)"
  >
    <form class="management-form" @submit.prevent="save">
      <label class="management-field">
        <span>Название пространства</span>
        <InputText v-model="draft.name" maxlength="120" required autofocus />
      </label>

      <IconPicker v-model="draft.icon" v-model:color="draft.color" />

      <p v-if="workspace?.is_default" class="management-hint">
        Это системное пространство Life. Его можно переименовать и настроить,
        но удалить нельзя.
      </p>

      <div class="management-footer">
        <div class="management-danger-area">
          <Button
            v-if="!workspace?.is_default && !confirmDelete.visible"
            type="button"
            label="Удалить"
            icon="pi pi-trash"
            severity="danger"
            text
            :disabled="busy.save || busy.remove"
            @click="confirmDelete.visible = true"
          />

          <template v-else-if="confirmDelete.visible">
            <span class="management-confirm-text">
              Удалить пространство вместе с его данными?
            </span>
            <Button
              type="button"
              label="Да, удалить"
              severity="danger"
              size="small"
              :loading="busy.remove"
              @click="removeWorkspace"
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

.management-hint {
  margin: -3px 0 0;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--text-muted);
  font-size: 11px;
  line-height: 1.5;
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