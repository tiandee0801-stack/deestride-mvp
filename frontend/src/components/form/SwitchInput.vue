<script setup lang="ts">
const props = defineProps<{
  modelValue: boolean
  label?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
}>()

function toggle() {
  emit('update:modelValue', !props.modelValue)
}
</script>

<template>
  <div class="switch-container" @click="toggle">
    <div class="switch" :class="{ active: modelValue }">
      <div class="switch-thumb"></div>
    </div>
    <span v-if="label" class="switch-label">{{ label }}</span>
  </div>
</template>

<style scoped>
.switch-container {
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
}

.switch {
  position: relative;
  width: 44px;
  height: 26px;
  background-color: #E5E7EB;
  border-radius: 13px;
  transition: background-color 0.2s ease;
}

.switch.active {
  background-color: var(--color-primary);
}

.switch-thumb {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 22px;
  height: 22px;
  background-color: #FFFFFF;
  border-radius: 50%;
  transition: transform 0.2s ease;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.switch.active .switch-thumb {
  transform: translateX(18px);
}

.switch-label {
  font-size: 14px;
  color: var(--color-text-primary);
}
</style>
