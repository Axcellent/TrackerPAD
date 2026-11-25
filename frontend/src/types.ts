export type Priority = 'high' | 'medium' | 'low'
export type SystemPriority = 'red' | 'yellow' | 'green'
export type WorkspaceRole = 'owner' | 'moderator' | 'participant' | 'user'
export type SectionRole = 'participant' | 'user'

export interface User {
  id: number
  email: string
  display_name: string
  timezone: string
  experience: number
  rank_level: number
}
export interface Workspace {
  id: number
  name: string
  icon: string
  color: string
  owner_id: number
  is_default: boolean
  my_role?: WorkspaceRole
}
export interface Section {
  id: number
  workspace_id: number
  name: string
  icon: string
  color: string
  position: number
}
export interface Tag {
  id: number
  workspace_id: number
  name: string
  color: string
}
export interface Subtask {
  id: number
  task_id: number
  title: string
  completed: boolean
  estimated_minutes: number
  position: number
}
export interface Task {
  id: number
  workspace_id: number
  section_id: number
  title: string
  description_md: string
  completed: boolean
  created_by: number
  curator_id: number | null
  assignee_id: number | null
  user_priority: Priority
  system_priority: SystemPriority
  complexity: number
  estimated_minutes: number
  calculated_minutes: number
  spent_seconds: number
  deadline: string | null
  position: number
  subtasks: Subtask[]
  tags: Tag[]
  workspace_name?: string | null
  section_name?: string | null
  completed_subtasks: number
  total_subtasks: number
}
