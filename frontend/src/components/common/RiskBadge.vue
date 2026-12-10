<script setup lang="ts">
defineProps<{
  level: 'high' | 'medium' | 'low'
}>()

const levelMap = {
  high: { label: '高风险', class: 'level-high' },
  medium: { label: '中风险', class: 'level-medium' },
  low: { label: '低风险', class: 'level-low' }
}
</script>

<template>
  <span class="risk-badge" :class="levelMap[level].class">
    {{ levelMap[level].label }}
  </span>
</template>

<style scoped>
.risk-badge {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 8px;
  font-size: 12px;
  font-weight: 500;
  border-radius: 9999px;
  white-space: nowrap;
}

.level-high {
  background-color: #FEE2E2;
  color: #DC2626;
}

.level-medium {
  background-color: #FEF3C7;
  color: #D97706;
}

.level-low {
  background-color: #F3F4F6;
  color: #6B7280;
}
</style>
