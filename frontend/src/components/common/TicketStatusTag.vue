<script setup lang="ts">
defineProps<{
  status: 'pending' | 'processing' | 'replied' | 'closed'
}>()

const statusMap = {
  pending: { label: '待处理', class: 'status-pending' },
  processing: { label: '处理中', class: 'status-processing' },
  replied: { label: '已回复', class: 'status-replied' },
  closed: { label: '已关闭', class: 'status-closed' }
}
</script>

<template>
  <span class="ticket-status-tag" :class="statusMap[status].class">
    {{ statusMap[status].label }}
  </span>
</template>

<style scoped>
.ticket-status-tag {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 8px;
  font-size: 12px;
  font-weight: 500;
  border-radius: 9999px;
  white-space: nowrap;
}

.status-pending {
  background-color: #FEF3C7;
  color: #D97706;
}

.status-processing,
.status-replied {
  background-color: #E6F7F6;
  color: #0EA5A0;
}

.status-closed {
  background-color: #F3F4F6;
  color: #6B7280;
}
</style>
