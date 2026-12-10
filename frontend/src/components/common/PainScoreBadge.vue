<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  score: number
  variant?: 'circle' | 'rect'
}>()

const scoreClass = computed(() => {
  if (props.score >= 8) return 'score-high'
  if (props.score === 7) return 'score-medium'
  return 'score-low'
})
</script>

<template>
  <span
    class="pain-score-badge"
    :class="[scoreClass, variant === 'rect' ? 'rect' : 'circle']"
  >
    {{ score }}
  </span>
</template>

<style scoped>
.pain-score-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
}

.circle {
  width: 32px;
  height: 32px;
  border-radius: 50%;
}

.rect {
  height: 24px;
  padding: 0 8px;
  border-radius: 4px;
}

.score-low {
  background-color: #E6F7F6;
  color: #0EA5A0;
}

.score-medium {
  background-color: #FEF3C7;
  color: #D97706;
}

.score-high {
  background-color: #FEE2E2;
  color: #DC2626;
}
</style>
