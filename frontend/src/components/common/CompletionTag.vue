<script setup lang="ts">
defineProps<{
  status: 'completed' | 'partial' | 'incomplete'
}>()

const statusMap = {
  completed: { label: '全部完成', class: 'status-completed' },
  partial: { label: '部分完成', class: 'status-partial' },
  incomplete: { label: '未完成', class: 'status-incomplete' }
}
</script>

<template>
  <span class="completion-tag" :class="statusMap[status].class">
    {{ statusMap[status].label }}
  </span>
</template>

<style scoped>
.completion-tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 8px;
  font-size: 12px;
  font-weight: 500;
  border-radius: 9999px;
  white-space: nowrap;
}

.status-completed {
  background-color: #DCFCE7;
  color: #16A34A;
}

.status-partial {
  background-color: #FEF3C7;
  color: #D97706;
}

.status-incomplete {
  background-color: #FEE2E2;
  color: #DC2626;
}
</style>
