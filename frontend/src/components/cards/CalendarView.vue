<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  checkins: { date: string; painScore: number }[]
  currentMonth?: Date
}>()

const emit = defineEmits<{
  (e: 'dateClick', date: string): void
  (e: 'monthChange'): void
}>()

const viewDate = ref(props.currentMonth || new Date())
const selectedDate = ref('')

const year = computed(() => viewDate.value.getFullYear())
const month = computed(() => viewDate.value.getMonth())

const monthNames = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']
const weekDays = ['日', '一', '二', '三', '四', '五', '六']

const checkinMap = computed(() => {
  const map = new Map<string, number>()
  props.checkins.forEach(c => {
    map.set(c.date, c.painScore)
  })
  return map
})

const daysInMonth = computed(() => {
  const firstDay = new Date(year.value, month.value, 1).getDay()
  const lastDate = new Date(year.value, month.value + 1, 0).getDate()

  const days: {
    date: number
    dateStr: string
    hasCheckin: boolean
    painScore: number
    isToday: boolean
    isFuture: boolean
  }[] = []

  for (let i = 0; i < firstDay; i++) {
    days.push({
      date: 0,
      dateStr: '',
      hasCheckin: false,
      painScore: 0,
      isToday: false,
      isFuture: false
    })
  }

  const today = new Date()
  today.setHours(0, 0, 0, 0)

  for (let d = 1; d <= lastDate; d++) {
    const date = new Date(year.value, month.value, d)
    const dateStr = `${year.value}-${String(month.value + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`
    const isToday = date.getTime() === today.getTime()
    const isFuture = date > today
    const painScore = checkinMap.value.get(dateStr) || 0
    const hasCheckin = checkinMap.value.has(dateStr)

    days.push({ date: d, dateStr, hasCheckin, painScore, isToday, isFuture })
  }

  return days
})

function prevMonth() {
  viewDate.value = new Date(year.value, month.value - 1, 1)
  selectedDate.value = ''
  emit('monthChange')
}

function nextMonth() {
  viewDate.value = new Date(year.value, month.value + 1, 1)
  selectedDate.value = ''
  emit('monthChange')
}

function handleDayClick(day: typeof daysInMonth.value[0]) {
  if (day.date === 0 || day.isFuture) return
  selectedDate.value = day.dateStr
  emit('dateClick', day.dateStr)
}
</script>

<template>
  <div class="calendar-view">
    <div class="calendar-header">
      <button type="button" class="calendar-nav" @click="prevMonth">◀</button>
      <span class="calendar-title">{{ year }} 年 {{ monthNames[month] }}</span>
      <button type="button" class="calendar-nav" @click="nextMonth">▶</button>
    </div>

    <div class="calendar-weekdays">
      <span v-for="day in weekDays" :key="day" class="weekday">{{ day }}</span>
    </div>

    <div class="calendar-days">
      <button
        v-for="(day, index) in daysInMonth"
        :key="index"
        type="button"
        class="calendar-day"
        :class="{
          empty: day.date === 0,
          today: day.isToday,
          future: day.isFuture,
          'has-checkin': day.hasCheckin,
          'high-risk': day.hasCheckin && day.painScore >= 8,
          selected: day.dateStr !== '' && day.dateStr === selectedDate
        }"
        :disabled="day.date === 0 || day.isFuture"
        @click="handleDayClick(day)"
      >
        {{ day.date || '' }}
      </button>
    </div>

    <div class="calendar-legend">
      <span class="legend-item">
        <span class="legend-dot checkin"></span>
        已打卡
      </span>
      <span class="legend-item">
        <span class="legend-dot high-risk"></span>
        高风险
      </span>
      <span class="legend-item">
        <span class="legend-dot today"></span>
        今日
      </span>
    </div>
  </div>
</template>

<style scoped>
.calendar-view {
  background-color: #FFFFFF;
  border-radius: 8px;
  padding: 16px;
}

.calendar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.calendar-nav {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 4px;
  color: var(--color-text-secondary);
}

.calendar-nav:hover {
  background-color: var(--color-bg-page);
}

.calendar-title {
  font-size: 16px;
  font-weight: 600;
}

.calendar-weekdays {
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

.calendar-days {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
  justify-items: center;
  align-items: center;
}

.calendar-day {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  border-radius: 50%;
  background: none;
  color: var(--color-text-primary);
  transition: all 0.2s ease;
  padding: 0;
  line-height: 1;
}

.calendar-day:not(.empty):not(.future):hover {
  background-color: var(--color-bg-page);
}

.calendar-day.empty {
  cursor: default;
}

.calendar-day.future {
  color: var(--color-text-disabled);
  cursor: not-allowed;
}

.calendar-day.today {
  border: 2px solid var(--color-deep-plum);
}

.calendar-day.selected {
  outline: 2px solid var(--color-text-primary);
  outline-offset: 2px;
}

.calendar-day.has-checkin {
  background-color: var(--color-deep-plum);
  color: #FFFFFF;
}

.calendar-day.high-risk {
  background-color: var(--color-risk-high);
  color: #FFFFFF;
}

.calendar-legend {
  display: flex;
  justify-content: center;
  gap: 16px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--color-border);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.legend-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.legend-dot.checkin {
  background-color: var(--color-deep-plum);
}

.legend-dot.high-risk {
  background-color: var(--color-risk-high);
}

.legend-dot.today {
  border: 2px solid var(--color-deep-plum);
  background: none;
}
</style>
