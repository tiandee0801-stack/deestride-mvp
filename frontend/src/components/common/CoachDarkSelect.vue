<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

export type CoachDarkSelectOption = {
  label: string
  value: string
}

const props = withDefaults(
  defineProps<{
    modelValue: string
    options: CoachDarkSelectOption[]
    placeholder?: string
    fullWidth?: boolean
  }>(),
  { placeholder: '请选择', fullWidth: false }
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const open = ref(false)
const rootRef = ref<HTMLElement | null>(null)

const selectedLabel = computed(() => {
  const hit = props.options.find((o) => o.value === props.modelValue)
  return hit?.label ?? props.placeholder
})

const hasValue = computed(() =>
  props.options.some((o) => o.value === props.modelValue)
)

function toggle() {
  open.value = !open.value
}

function close() {
  open.value = false
}

function selectOption(value: string) {
  emit('update:modelValue', value)
  close()
}

function onDocumentPointerDown(e: MouseEvent) {
  const el = rootRef.value
  if (!el || !open.value) return
  if (!el.contains(e.target as Node)) {
    close()
  }
}

function onDocumentKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && open.value) {
    close()
  }
}

onMounted(() => {
  document.addEventListener('pointerdown', onDocumentPointerDown)
  document.addEventListener('keydown', onDocumentKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown)
  document.removeEventListener('keydown', onDocumentKeydown)
})
</script>

<template>
  <div
    ref="rootRef"
    class="cds-root"
    :class="{ 'cds-full': fullWidth, 'is-open': open }"
  >
    <button
      type="button"
      class="cds-trigger"
      :aria-expanded="open"
      aria-haspopup="listbox"
      @click="toggle"
    >
      <span class="cds-label" :class="{ 'is-placeholder': !hasValue }">{{ selectedLabel }}</span>
      <svg
        class="cds-chevron"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <path
          d="M6 9l6 6 6-6"
          stroke="currentColor"
          stroke-width="2.2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </button>

    <div v-show="open" class="cds-panel" role="listbox">
      <button
        v-for="opt in options"
        :key="opt.value"
        type="button"
        class="cds-option"
        :class="{ 'is-selected': opt.value === modelValue }"
        role="option"
        :aria-selected="opt.value === modelValue"
        @click="selectOption(opt.value)"
      >
        <svg
          v-if="opt.value === modelValue"
          class="cds-check"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="M5 12l5 5L19 7"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
        <span class="cds-option-text">{{ opt.label }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.cds-root {
  position: relative;
  display: inline-block;
  min-width: 120px;
  font-family: inherit;
}

.cds-full {
  display: block;
  width: 100%;
  min-width: 0;
}

.cds-trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
  min-height: 42px;
  padding: 10px 14px;
  font-size: 14px;
  font-family: inherit;
  font-weight: 500;
  color: #e2e8f0;
  text-align: left;
  cursor: pointer;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 14px;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease,
    background 0.15s ease;
}

.cds-label.is-placeholder {
  color: #64748b;
  font-weight: 400;
}

.cds-root:hover .cds-trigger,
.cds-root.is-open .cds-trigger {
  border-color: rgba(56, 189, 248, 0.38);
}

.cds-trigger:focus-visible {
  outline: none;
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}

.cds-chevron {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  color: #94a3b8;
  transition: transform 0.18s ease, color 0.15s ease;
}

.cds-root.is-open .cds-chevron {
  transform: rotate(180deg);
  color: #7dd3fc;
}

.cds-panel {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 200;
  padding: 6px;
  background: #07142f;
  border: 1px solid rgba(125, 211, 252, 0.22);
  border-radius: 14px;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.35);
  max-height: 280px;
  overflow-y: auto;
}

.cds-option {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 10px 12px;
  font-size: 14px;
  font-family: inherit;
  font-weight: 500;
  color: #e2e8f0;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: none;
  border-radius: 10px;
  transition: background 0.12s ease, color 0.12s ease;
}

.cds-option:hover {
  background: rgba(56, 189, 248, 0.12);
}

.cds-option.is-selected {
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.16);
}

.cds-check {
  width: 14px;
  height: 14px;
  flex-shrink: 0;
  color: #7dd3fc;
}

.cds-option-text {
  flex: 1;
  min-width: 0;
}
</style>
