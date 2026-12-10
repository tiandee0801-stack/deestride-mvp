<script setup lang="ts">
defineProps<{
  level: 'high' | 'medium' | 'low'
  message: string
}>()
</script>

<template>
  <div class="risk-alert" :class="`risk-${level}`">
    <span class="risk-icon">{{ level === 'low' ? 'ℹ️' : '⚠️' }}</span>
    <span class="risk-message">{{ message }}</span>
  </div>
</template>

<style scoped>
.risk-alert {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.5;
}

.risk-icon {
  flex-shrink: 0;
}

.risk-message {
  flex: 1;
}

.risk-high {
  background-color: #FEE2E2;
  color: #DC2626;
  border: 1px solid #DC2626;
}

.risk-medium {
  background-color: #FEF3C7;
  color: #D97706;
  border: 1px solid #D97706;
}

.risk-low {
  background-color: #F3F4F6;
  color: #6B7280;
  border: 1px solid #E5E7EB;
}
</style>
