<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useToast } from 'primevue/usetoast'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import Select from 'primevue/select'
import { api, getErrorMessage } from '@/api/http'
import type { Section, Workspace } from '@/types'

interface Member {
  id: number
  display_name: string
  email: string
  role: WorkspaceRoleValue
}

type WorkspaceRoleValue = 'owner' | 'moderator' | 'participant' | 'user'
type SectionRoleValue = 'participant' | 'user'

interface SectionGrant {
  id: number
  role: SectionRoleValue
}

const props = defineProps<{
  visible: boolean
  workspace: Workspace | null
  sections: Section[]
}>()

const emit = defineEmits<{ 'update:visible': [value: boolean] }>()

const toast = useToast()
const members = ref<Member[]>([])
const sectionGrants = ref<Map<number, SectionGrant>>(new Map())
const activeTab = ref<'workspace' | 'section'>('workspace')
const selectedSectionId = ref<number | null>(null)
const loading = ref(false)
const busyMemberId = ref<number | null>(null)
const busySectionMemberId = ref<number | null>(null)

const workspaceRoleOptions: { label: string; value: WorkspaceRoleValue }[] = [
  { label: 'Модератор', value: 'moderator' },
  { label: 'Обычный', value: 'participant' },
  { label: 'Просмотр', value: 'user' },
]

const roleLabels: Record<WorkspaceRoleValue, string> = {
  owner: 'Владелец',
  moderator: 'Модератор',
  participant: 'Участник',
  user: 'Наблюдатель',
}

const sectionRoleOptions: { label: string; value: string }[] = [
  { label: 'По роли пространства', value: 'inherit' },
  { label: 'Редактирование', value: 'participant' },
  { label: 'Просмотр', value: 'user' },
]

const canManage = computed(() =>
  ['owner', 'moderator'].includes(props.workspace?.my_role || ''),
)

const isOwner = computed(() => props.workspace?.my_role === 'owner')

const selectedSection = computed(
  () =>
    props.sections.find((section) => section.id === selectedSectionId.value) ||
    null,
)

watch(
  () => [props.visible, props.workspace?.id] as const,
  async ([visible]) => {
    if (visible && props.workspace) {
      activeTab.value = 'workspace'
      selectedSectionId.value = props.sections[0]?.id ?? null
      await loadMembers()
      if (selectedSectionId.value) {
        await loadSectionGrants(selectedSectionId.value)
      }
    }
  },
)

watch(selectedSectionId, async (sectionId) => {
  if (props.visible && sectionId) {
    await loadSectionGrants(sectionId)
  } else {
    sectionGrants.value = new Map()
  }
})

async function loadMembers() {
  if (!props.workspace) return

  loading.value = true

  try {
    const { data } = await api.get<Member[]>(
      `/workspaces/${props.workspace.id}/members`,
    )
    members.value = data
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить участников',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    loading.value = false
  }
}

async function loadSectionGrants(sectionId: number) {
  sectionGrants.value = new Map()

  try {
    const { data } = await api.get<{ id: number; role: SectionRoleValue }[]>(
      `/sections/${sectionId}/members`,
    )
    sectionGrants.value = new Map<number, SectionGrant>(
      data.map(
        (item) => [item.id, { id: item.id, role: item.role }] as const,
      ),
    )
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось загрузить доступы к разделу',
      detail: getErrorMessage(error),
      life: 3500,
    })
  }
}

function roleOptionsFor(member: Member) {
  if (member.role === 'owner' || (!isOwner.value && member.role === 'moderator')) {
    return []
  }
  return isOwner.value
    ? workspaceRoleOptions
    : workspaceRoleOptions.filter((option) => option.value !== 'moderator')
}

async function changeWorkspaceRole(member: Member, role: WorkspaceRoleValue) {
  if (!props.workspace || role === member.role || !canManage.value) return

  busyMemberId.value = member.id

  try {
    await api.patch(`/workspaces/${props.workspace.id}/members/${member.id}`, {
      role,
    })
    member.role = role
    toast.add({
      severity: 'success',
      summary: 'Роль участника изменена',
      life: 1500,
    })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось изменить роль',
      detail: getErrorMessage(error),
      life: 4000,
    })
    await loadMembers()
  } finally {
    busyMemberId.value = null
  }
}

async function removeWorkspaceMember(member: Member) {
  if (!props.workspace || member.role === 'owner' || !canManage.value) return

  const accepted = window.confirm(
    `Удалить ${member.display_name} из пространства? Доступ к его разделам также будет удалён.`,
  )
  if (!accepted) return

  busyMemberId.value = member.id

  try {
    await api.delete(
      `/workspaces/${props.workspace.id}/members/${member.id}`,
    )
    members.value = members.value.filter((item) => item.id !== member.id)
    toast.add({ severity: 'success', summary: 'Участник удалён', life: 1500 })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось удалить участника',
      detail: getErrorMessage(error),
      life: 4000,
    })
  } finally {
    busyMemberId.value = null
  }
}

function sectionRoleValue(memberId: number): string {
  return sectionGrants.value.get(memberId)?.role ?? 'inherit'
}

async function changeSectionRole(member: Member, value: string) {
  if (!selectedSection.value || !canManage.value) return

  const current = sectionRoleValue(member.id)
  if (current === value) return

  busySectionMemberId.value = member.id

  try {
    if (value === 'inherit') {
      if (current !== 'inherit') {
        await api.delete(
          `/sections/${selectedSection.value.id}/members/${member.id}`,
        )
        const next = new Map(sectionGrants.value)
        next.delete(member.id)
        sectionGrants.value = next
      }
    } else {
      await api.put(
        `/sections/${selectedSection.value.id}/members/${member.id}`,
        { role: value },
      )
      const next = new Map(sectionGrants.value)
      next.set(member.id, { id: member.id, role: value as SectionRoleValue })
      sectionGrants.value = next
    }

    toast.add({
      severity: 'success',
      summary: 'Доступ к разделу обновлён',
      life: 1500,
    })
  } catch (error) {
    toast.add({
      severity: 'error',
      summary: 'Не удалось изменить доступ',
      detail: getErrorMessage(error),
      life: 4000,
    })
    await loadSectionGrants(selectedSection.value.id)
  } finally {
    busySectionMemberId.value = null
  }
}
</script>

<template>
  <Dialog
    :visible="visible"
    modal
    header="Участники и доступы"
    :style="{ width: 'min(720px, 96vw)' }"
    @update:visible="emit('update:visible', $event)"
  >
    <div class="members-manager">
      <div class="members-tabs" role="tablist" aria-label="Управление доступом">
        <button
          type="button"
          role="tab"
          :aria-selected="activeTab === 'workspace'"
          :class="{ active: activeTab === 'workspace' }"
          @click="activeTab = 'workspace'"
        >
          <i class="pi pi-users" />
          Пространство
        </button>

        <button
          type="button"
          role="tab"
          :aria-selected="activeTab === 'section'"
          :class="{ active: activeTab === 'section' }"
          :disabled="!sections.length"
          @click="activeTab = 'section'"
        >
          <i class="pi pi-folder" />
          Разделы
        </button>
      </div>

      <div v-if="activeTab === 'workspace'" class="members-panel">
        <div class="members-panel-heading">
          <div>
            <strong>Роли в пространстве</strong>
            <p>Роль определяет общие права пользователя внутри пространства.</p>
          </div>
          <span class="members-count">{{ members.length }} участников</span>
        </div>

        <div v-if="loading" class="members-loading">
          <i class="pi pi-spin pi-spinner" />
          Загружаем участников…
        </div>

        <div v-else-if="!members.length" class="members-empty">
          В пространстве пока нет участников.
        </div>

        <div v-else class="member-list">
          <div v-for="member in members" :key="member.id" class="member-row">
            <div class="member-avatar">
              {{ member.display_name.slice(0, 1).toUpperCase() }}
            </div>

            <div class="member-identity">
              <strong>{{ member.display_name }}</strong>
              <span>{{ member.email }}</span>
            </div>

            <div class="member-role-control">
              <span
                v-if="!canManage || !roleOptionsFor(member).length"
                class="member-role-readonly"
                :class="`role-${member.role}`"
              >
                {{ roleLabels[member.role] }}
              </span>

              <Select
                v-else
                :model-value="member.role"
                :options="roleOptionsFor(member)"
                option-label="label"
                option-value="value"
                size="small"
                :disabled="busyMemberId === member.id"
                :loading="busyMemberId === member.id"
                @update:model-value="changeWorkspaceRole(member, $event)"
              />
            </div>

            <Button
              v-if="
                canManage &&
                member.role !== 'owner' &&
                (isOwner || ['participant', 'user'].includes(member.role))
              "
              icon="pi pi-user-minus"
              severity="danger"
              text
              rounded
              size="small"
              aria-label="Удалить участника"
              :loading="busyMemberId === member.id"
              @click="removeWorkspaceMember(member)"
            />
          </div>
        </div>

        <p class="members-note">
          Владелец управляет всеми ролями. Модератор может менять роли участников
          и пользователей, но не назначать модераторов и не управлять владельцем
          или другими модераторами.
        </p>
      </div>

      <div v-else class="members-panel">
        <div class="section-access-heading">
          <div>
            <strong>Доступ к разделу</strong>
            <p>
              Можно назначить участнику расширенные права только в выбранном
              разделе.
            </p>
          </div>
          <Select
            v-model="selectedSectionId"
            :options="sections"
            option-label="name"
            option-value="id"
            placeholder="Выберите раздел"
          />
        </div>

        <div v-if="!selectedSection" class="members-empty">
          Сначала создайте раздел.
        </div>

        <div v-else-if="!canManage" class="members-note">
          Просмотр ролей доступен владельцу и модератору, которые могут изменять
          доступы.
        </div>

        <div v-else class="member-list">
          <div v-for="member in members" :key="member.id" class="member-row">
            <div class="member-avatar">
              {{ member.display_name.slice(0, 1).toUpperCase() }}
            </div>

            <div class="member-identity">
              <strong>{{ member.display_name }}</strong>
              <span>
                {{ member.email }} ·
                {{
                  member.role === 'participant'
                    ? 'участник пространства'
                    : member.role === 'user'
                      ? 'пользователь пространства'
                      : member.role
                }}
              </span>
            </div>

            <div class="member-role-control">
              <span
                v-if="member.role !== 'user'"
                class="member-role-readonly"
                :class="`role-${member.role}`"
              >
                {{ roleLabels[member.role] }} — права пространства
              </span>

              <Select
                v-else
                :model-value="sectionRoleValue(member.id)"
                :options="sectionRoleOptions"
                option-label="label"
                option-value="value"
                size="small"
                :disabled="busySectionMemberId === member.id"
                @update:model-value="changeSectionRole(member, $event)"
              />
            </div>
          </div>
        </div>

        <p class="members-note">
          «По роли пространства» удаляет отдельное назначение для раздела. Роль
          «Участник раздела» повышает права пользователя пространства до уровня
          участника только в этом разделе. У владельцев, модераторов и участников
          права уже определяются ролью пространства.
        </p>
      </div>
    </div>
  </Dialog>
</template>

<style scoped>
.members-manager {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-height: 250px;
}

.members-tabs {
  display: flex;
  gap: 5px;
  padding: 4px;
  border-radius: 11px;
  background: var(--surface-soft);
}

.members-tabs button {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  flex: 1;
  padding: 10px 12px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--text-muted);
  font-size: 11px;
  font-weight: 700;
}

.members-tabs button.active {
  color: var(--accent);
  background: var(--surface);
  box-shadow: 0 2px 8px rgba(25, 35, 55, 0.07);
}

.members-tabs button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.members-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.members-panel-heading,
.section-access-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.members-panel-heading strong,
.section-access-heading strong {
  color: var(--text);
  font-size: 12px;
}

.members-panel-heading p,
.section-access-heading p {
  margin: 3px 0 0;
  color: var(--text-muted);
  font-size: 10px;
  line-height: 1.45;
}

.members-count {
  color: var(--text-muted);
  font-size: 10px;
  white-space: nowrap;
}

.section-access-heading :deep(.p-select) {
  width: min(230px, 48%);
}

.member-list {
  display: flex;
  flex-direction: column;
  max-height: 390px;
  overflow: auto;
  border: 1px solid var(--border);
  border-radius: 12px;
}

.member-row {
  min-height: 62px;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 11px;
  border-bottom: 1px solid var(--border);
}

.member-row:last-child {
  border-bottom: 0;
}

.member-avatar {
  width: 34px;
  height: 34px;
  flex: 0 0 34px;
  display: grid;
  place-items: center;
  border-radius: 11px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 800;
}

.member-identity {
  display: flex;
  flex: 1;
  min-width: 80px;
  flex-direction: column;
  gap: 3px;
}

.member-identity strong {
  overflow: hidden;
  color: var(--text);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.member-identity span {
  overflow: hidden;
  color: var(--text-muted);
  font-size: 9px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.member-role-control {
  width: 180px;
  flex: 0 0 180px;
}

.member-role-control :deep(.p-select) {
  width: 100%;
}

.member-role-readonly {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  padding: 8px 9px;
  border-radius: 8px;
  background: var(--surface-soft);
  color: var(--text-muted);
  font-size: 10px;
  font-weight: 700;
}

.role-owner {
  color: #8065bd;
  background: #f1edfa;
}

.role-moderator {
  color: #237b70;
  background: #e8f5f2;
}

.role-participant {
  color: #5578bb;
  background: #edf2fc;
}

.role-user {
  color: #7b8495;
  background: #f0f2f5;
}

.members-note {
  margin: 0;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--text-muted);
  font-size: 10px;
  line-height: 1.55;
}

.members-loading,
.members-empty {
  padding: 35px 12px;
  color: var(--text-muted);
  text-align: center;
  font-size: 11px;
}

@media (max-width: 540px) {
  .member-row {
    gap: 7px;
    padding: 8px;
  }

  .member-role-control {
    width: 135px;
    flex-basis: 135px;
  }

  .section-access-heading {
    align-items: flex-start;
    flex-direction: column;
  }

  .section-access-heading :deep(.p-select) {
    width: 100%;
  }
}
</style>