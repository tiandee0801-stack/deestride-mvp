<script setup lang="ts">
import StageTag from '@/components/common/StageTag.vue'
import CompletionTag from '@/components/common/CompletionTag.vue'
import PainScoreBadge from '@/components/common/PainScoreBadge.vue'

defineProps<{
  id: number
  date: string
  stage: 'protect' | 'recover' | 'strengthen' | 'return'
  title?: string
  content: string
  completion: 'completed' | 'partial' | 'incomplete'
  painScore: number
}>()

const emit = defineEmits<{
  (e: 'click', id: number): void
}>()
</script>

<template>
  <div class="log-card" @click="emit('click', id)">
    <div class="log-header">
      <span class="log-date">{{ date }}</span>
      <StageTag :stage="stage" />
    </div>
    <div v-if="title" class="log-card-title">{{ title }}</div>
    <div class="log-content">{{ content }}</div>
    <div class="log-footer">
      <CompletionTag :status="completion" />
      <div class="log-pain">
        <span class="pain-label">疼痛评分</span>
        <PainScoreBadge :score="painScore" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.log-card {
  background-color: #FFFFFF;
  border-radius: 8px;
  box-shadow: var(--shadow-sm);
  padding: 16px;
  cursor: pointer;
  transition: box-shadow 0.2s ease;
}

.log-card:hover {
  box-shadow: var(--shadow-md);
}

.log-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.log-date {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-primary);
}

.log-card-title {
  font-size: 12px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--color-text-primary);
  margin: 0 0 8px;
}

.log-content {
  font-size: 14px;
  color: var(--color-text-secondary);
  margin-bottom: 12px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.log-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.log-pain {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pain-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}
</style>
