<script setup lang="ts">
import { ref, computed, watch } from 'vue'

const props = defineProps<{
  modelValue: string
  placeholder?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const showPicker = ref(false)
const currentDate = ref(new Date())
const selectedDate = ref(props.modelValue ? new Date(props.modelValue) : null)

const year = computed(() => currentDate.value.getFullYear())
const month = computed(() => currentDate.value.getMonth())

const monthNames = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']
const weekDays = ['日', '一', '二', '三', '四', '五', '六']

const daysInMonth = computed(() => {
  const firstDay = new Date(year.value, month.value, 1).getDay()
  const lastDate = new Date(year.value, month.value + 1, 0).getDate()

  const days: { date: number; disabled: boolean; isToday: boolean; isSelected: boolean }[] = []

  // Empty cells for days before the first of month
  for (let i = 0; i < firstDay; i++) {
    days.push({ date: 0, disabled: true, isToday: false, isSelected: false })
  }

  const today = new Date()
  today.setHours(0, 0, 0, 0)

  for (let d = 1; d <= lastDate; d++) {
    const date = new Date(year.value, month.value, d)
    const isToday = date.getTime() === today.getTime()
    const isSelected = !!(selectedDate.value &&
      date.getFullYear() === selectedDate.value.getFullYear() &&
      date.getMonth() === selectedDate.value.getMonth() &&
      date.getDate() === selectedDate.value.getDate())
    const disabled = date > today

    days.push({ date: d, disabled, isToday, isSelected })
  }

  return days
})

const displayValue = computed(() => {
  if (!props.modelValue) return ''
  const date = new Date(props.modelValue)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
})

function prevMonth() {
  currentDate.value = new Date(year.value, month.value - 1, 1)
}

function nextMonth() {
  currentDate.value = new Date(year.value, month.value + 1, 1)
}

function selectDate(day: { date: number; disabled: boolean }) {
  if (day.disabled || day.date === 0) return

  const date = new Date(year.value, month.value, day.date)
  selectedDate.value = date
  const formatted = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
  emit('update:modelValue', formatted)
  showPicker.value = false
}

watch(() => props.modelValue, (val) => {
  if (val) {
    selectedDate.value = new Date(val)
  }
})
</script>

<template>
  <div class="date-picker">
    <div class="date-input" @click="showPicker = !showPicker">
      <input
        type="text"
        :value="displayValue"
        :placeholder="placeholder || '选择日期'"
        readonly
        class="form-input"
      />
      <span class="date-icon">📅</span>
    </div>

    <div v-if="showPicker" class="date-picker-dropdown">
      <div class="picker-header">
        <button type="button" class="picker-nav" @click="prevMonth">◀</button>
        <span class="picker-title">{{ year }} 年 {{ monthNames[month] }}</span>
        <button type="button" class="picker-nav" @click="nextMonth">▶</button>
      </div>

      <div class="picker-weekdays">
        <span v-for="day in weekDays" :key="day" class="weekday">{{ day }}</span>
      </div>

      <div class="picker-days">
        <button
          v-for="(day, index) in daysInMonth"
          :key="index"
          type="button"
          class="picker-day"
          :class="{
            disabled: day.disabled,
            empty: day.date === 0,
            today: day.isToday,
            selected: day.isSelected
          }"
          :disabled="day.disabled || day.date === 0"
          @click="selectDate(day)"
        >
          {{ day.date || '' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.date-picker {
  position: relative;
}

.date-input {
  position: relative;
  cursor: pointer;
}

.date-input input {
  cursor: pointer;
  padding-right: 40px;
}

.date-icon {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  pointer-events: none;
}

.date-picker-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  margin-top: 4px;
  background: #FFFFFF;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  box-shadow: var(--shadow-md);
  padding: 12px;
  z-index: 100;
}

.picker-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.picker-nav {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 4px;
  color: var(--color-text-secondary);
}

.picker-nav:hover {
  background-color: var(--color-bg-page);
}

.picker-title {
  font-weight: 600;
}

.picker-weekdays {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
  margin-bottom: 8px;
}

.weekday {
  text-align: center;
  font-size: 12px;
  color: var(--color-text-secondary);
  padding: 4px 0;
}

.picker-days {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
}

.picker-day {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  font-size: 14px;
  background: none;
}

.picker-day:hover:not(.disabled):not(.empty) {
  background-color: var(--color-primary-light);
}

.picker-day.disabled {
  color: var(--color-text-disabled);
  cursor: not-allowed;
}

.picker-day.empty {
  cursor: default;
}

.picker-day.today {
  border: 2px solid var(--color-primary);
}

.picker-day.selected {
  background-color: var(--color-primary);
  color: #FFFFFF;
}
</style>
