export interface WorkspaceIconOption {
  value: string
  label: string
  primeClass: string
}

// Store stable keys in the database, not CSS classes supplied by the client.
export const workspaceIconOptions: WorkspaceIconOption[] = [
  { value: 'layers', label: 'Слои', primeClass: 'pi pi-clone' },
  { value: 'leaf', label: 'Личное пространство', primeClass: 'pi pi-leaf' },
  { value: 'briefcase', label: 'Работа', primeClass: 'pi pi-briefcase' },
  { value: 'graduation-cap', label: 'Учёба', primeClass: 'pi pi-graduation-cap' },
  { value: 'code', label: 'Разработка', primeClass: 'pi pi-code' },
  { value: 'book', label: 'Книги', primeClass: 'pi pi-book' },
  { value: 'home', label: 'Дом', primeClass: 'pi pi-home' },
  { value: 'heart', label: 'Личное', primeClass: 'pi pi-heart' },
  { value: 'bolt', label: 'Энергия', primeClass: 'pi pi-bolt' },
  { value: 'chart-line', label: 'Аналитика', primeClass: 'pi pi-chart-line' },
  { value: 'globe', label: 'Мир', primeClass: 'pi pi-globe' },
  { value: 'calendar', label: 'Планы', primeClass: 'pi pi-calendar' },
  { value: 'star', label: 'Избранное', primeClass: 'pi pi-star' },
  { value: 'building', label: 'Организация', primeClass: 'pi pi-building' },
  { value: 'users', label: 'Команда', primeClass: 'pi pi-users' },
  { value: 'lightbulb', label: 'Идеи', primeClass: 'pi pi-lightbulb' },
  { value: 'folder', label: 'Папка', primeClass: 'pi pi-folder' },
]

export const workspaceColorOptions = [
  '#7378df', '#3b82f6', '#0f9f8f', '#16a34a', '#84a62b', '#d59a32',
  '#e16b71', '#d05c9a', '#9b70d6', '#64748b', '#475569', '#0f766e',
]

export function primeIconClass(key: string | null | undefined): string {
  return workspaceIconOptions.find((option) => option.value === key)?.primeClass ?? 'pi pi-folder'
}
