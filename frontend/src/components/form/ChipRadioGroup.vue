<script setup lang="ts">
defineProps<{
  modelValue: string
  options: { value: string; label: string }[]
  name?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

function selectOption(value: string) {
  emit('update:modelValue', value)
}
</script>

<template>
  <div class="chip-radio-group">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      class="chip-radio"
      :class="{ selected: modelValue === option.value }"
      @click="selectOption(option.value)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<style scoped>
.chip-radio-group {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.chip-radio {
  flex: 1;
  min-width: 80px;
  height: 36px;
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 500;
  border-radius: 8px;
  background-color: #F3F4F6;
  color: #6B7280;
  border: 1px solid #E5E7EB;
  cursor: pointer;
  transition: all 0.2s ease;
}

.chip-radio:hover {
  background-color: #E5E7EB;
}

.chip-radio.selected {
  background-color: #E6F7F6;
  color: #0EA5A0;
  border-color: #0EA5A0;
}
</style>
