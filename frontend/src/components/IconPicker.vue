<script setup lang="ts">
import { workspaceColorOptions, workspaceIconOptions } from '@/utils/iconCatalog'

withDefaults(
  defineProps<{
    modelValue: string
    color: string
  }>(),
  {
    modelValue: 'folder',
    color: '#7378df',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  'update:color': [value: string]
}>()
</script>

<template>
  <div class="icon-picker">
    <div class="icon-picker-preview-row">
      <span class="icon-picker-preview" :style="{ backgroundColor: color }">
        <i
          :class="
            workspaceIconOptions.find((item) => item.value === modelValue)
              ?.primeClass || 'pi pi-folder'
          "
        />
      </span>

      <div>
        <strong>Внешний вид</strong>
        <p>Выберите значок и цвет для навигации.</p>
      </div>
    </div>

    <span class="icon-picker-label">Иконка</span>

    <div class="icon-picker-grid" role="group" aria-label="Иконка">
      <button
        v-for="option in workspaceIconOptions"
        :key="option.value"
        type="button"
        class="icon-picker-option"
        :class="{ selected: modelValue === option.value }"
        :title="option.label"
        :aria-label="option.label"
        :aria-pressed="modelValue === option.value"
        @click="emit('update:modelValue', option.value)"
      >
        <i :class="option.primeClass" />
      </button>
    </div>

    <span class="icon-picker-label">Цвет</span>

    <div class="icon-picker-colors" role="group" aria-label="Цвет">
      <button
        v-for="option in workspaceColorOptions"
        :key="option"
        type="button"
        class="icon-picker-color"
        :class="{ selected: color.toLowerCase() === option.toLowerCase() }"
        :style="{ backgroundColor: option }"
        :title="option"
        :aria-label="`Выбрать цвет ${option}`"
        :aria-pressed="color.toLowerCase() === option.toLowerCase()"
        @click="emit('update:color', option)"
      />
    </div>
  </div>
</template>

<style scoped>
.icon-picker {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.icon-picker-preview-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface-soft);
}

.icon-picker-preview {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  color: white;
  font-size: 17px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.25);
}

.icon-picker-preview-row strong {
  color: var(--text);
  font-size: 12px;
}

.icon-picker-preview-row p {
  margin: 3px 0 0;
  color: var(--text-muted);
  font-size: 10px;
}

.icon-picker-label {
  color: var(--text-muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.icon-picker-grid {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 6px;
}

.icon-picker-option {
  min-width: 0;
  height: 36px;
  display: grid;
  place-items: center;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--surface);
  color: var(--text-muted);
  font-size: 14px;
  transition: 0.15s ease;
}

.icon-picker-option:hover {
  border-color: var(--accent);
  color: var(--accent);
  background: var(--accent-soft);
}

.icon-picker-option.selected {
  color: var(--accent);
  border-color: var(--accent);
  background: var(--accent-soft);
  box-shadow: 0 0 0 1px var(--accent);
}

.icon-picker-colors {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  padding: 3px 1px;
}

.icon-picker-color {
  width: 25px;
  height: 25px;
  border: 2px solid white;
  border-radius: 50%;
  box-shadow: 0 0 0 1px var(--border);
}

.icon-picker-color.selected {
  box-shadow: 0 0 0 2px var(--accent);
  transform: scale(1.08);
}

@media (max-width: 480px) {
  .icon-picker-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}
</style>