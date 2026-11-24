import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/http'
import type { Workspace, Section } from '@/types'

export const useWorkspaceStore = defineStore('workspaces', () => {
  const workspaces = ref<Workspace[]>([])
  const sections = ref<Section[]>([])
  const currentWorkspace = ref<Workspace | null>(null)
  const currentSection = ref<Section | null>(null)
  const loading = ref(false)

  async function loadWorkspaces() {
    const { data } = await api.get<Workspace[]>('/workspaces')
    workspaces.value = data
    if (!currentWorkspace.value || !data.some((w) => w.id === currentWorkspace.value?.id)) {
      currentWorkspace.value = data.find((w) => w.is_default) || data[0] || null
    }
  }
  async function selectWorkspace(id: number) {
    const workspace = workspaces.value.find((w) => w.id === id)
    if (!workspace) return
    currentWorkspace.value = workspace
    await loadSections(id)
  }
  async function loadSections(workspaceId: number) {
    loading.value = true
    try {
      const { data } = await api.get<Section[]>(`/workspaces/${workspaceId}/sections`)
      sections.value = data
      if (!currentSection.value || !data.some((s) => s.id === currentSection.value?.id)) currentSection.value = data[0] || null
    } finally { loading.value = false }
  }
  return { workspaces, sections, currentWorkspace, currentSection, loading, loadWorkspaces, selectWorkspace, loadSections }
})
