<script setup lang="ts">
import TicketStatusTag from '@/components/common/TicketStatusTag.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'

defineProps<{
  id: number
  title: string
  status: 'pending' | 'replied' | 'closed'
  riskLevel: 'high' | 'medium' | 'low'
  triggerType: string
  createdAt: string
}>()

const emit = defineEmits<{
  (e: 'click', id: number): void
}>()

const triggerMap: Record<string, string> = {
  assessment: '自测建档',
  checkin: '每日打卡',
  training_log: '训练日志',
  message: 'AI 问答',
  manual: '用户请求'
}
</script>

<template>
  <div class="ticket-card" @click="emit('click', id)">
    <div class="ticket-header">
      <span class="ticket-title">{{ title }}</span>
      <TicketStatusTag :status="status" />
    </div>
    <div class="ticket-meta">
      <span class="ticket-trigger">触发：{{ triggerMap[triggerType] || triggerType }}</span>
      <span class="ticket-time">{{ createdAt }}</span>
    </div>
    <div class="ticket-footer">
      <RiskBadge :level="riskLevel" />
    </div>
  </div>
</template>

<style scoped>
.ticket-card {
  background-color: #FFFFFF;
  border-radius: 8px;
  box-shadow: var(--shadow-sm);
  padding: 16px;
  cursor: pointer;
  transition: box-shadow 0.2s ease;
}

.ticket-card:hover {
  box-shadow: var(--shadow-md);
}

.ticket-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 8px;
}

.ticket-title {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-primary);
  flex: 1;
  margin-right: 12px;
}

.ticket-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.ticket-footer {
  display: flex;
  justify-content: flex-end;
}
</style>
