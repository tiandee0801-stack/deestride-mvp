<script setup lang="ts">
defineProps<{
  title: string
  count?: number
  badgeColor?: 'red' | 'orange' | 'primary' | 'gray'
  items: { id: number | string; label: string; meta?: string; isHighRisk?: boolean }[]
  emptyText?: string
}>()

const emit = defineEmits<{
  (e: 'viewAll'): void
  (e: 'itemClick', id: number | string): void
}>()
</script>

<template>
  <div class="dashboard-card">
    <div class="card-header">
      <span class="card-title">{{ title }}</span>
      <span
        v-if="count !== undefined && count > 0"
        class="card-badge"
        :class="`badge-${badgeColor || 'primary'}`"
      >
        {{ count > 99 ? '99+' : count }}
      </span>
    </div>

    <div class="card-content">
      <template v-if="items.length > 0">
        <div
          v-for="item in items"
          :key="item.id"
          class="card-item"
          :class="{ 'high-risk': item.isHighRisk }"
          @click="emit('itemClick', item.id)"
        >
          <span class="item-label">{{ item.label }}</span>
          <span v-if="item.meta" class="item-meta">{{ item.meta }}</span>
        </div>
      </template>
      <div v-else class="card-empty">
        {{ emptyText || '暂无数据' }}
      </div>
    </div>

    <div class="card-footer" @click="emit('viewAll')">
      查看全部 →
    </div>
  </div>
</template>

<style scoped>
.dashboard-card {
  background-color: #FFFFFF;
  border-radius: 8px;
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px;
  border-bottom: 1px solid var(--color-border);
}

.card-title {
  font-size: 16px;
  font-weight: 600;
}

.card-badge {
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 24px;
  padding: 0 8px;
  font-size: 12px;
  font-weight: 600;
  border-radius: 12px;
  color: #FFFFFF;
}

.badge-red {
  background-color: #DC2626;
}

.badge-orange {
  background-color: #D97706;
}

.badge-primary {
  background-color: var(--color-primary);
}

.badge-gray {
  background-color: #6B7280;
}

.card-content {
  padding: 8px 0;
  max-height: 240px;
  overflow-y: auto;
}

.card-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  cursor: pointer;
  transition: background-color 0.2s ease;
}

.card-item:hover {
  background-color: var(--color-bg-page);
}

.card-item.high-risk {
  border-left: 4px solid #DC2626;
  padding-left: 12px;
}

.item-label {
  font-size: 14px;
  color: var(--color-text-primary);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.item-meta {
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-left: 12px;
}

.card-empty {
  padding: 24px 16px;
  text-align: center;
  font-size: 14px;
  color: var(--color-text-secondary);
}

.card-footer {
  padding: 12px 16px;
  border-top: 1px solid var(--color-border);
  text-align: center;
  font-size: 14px;
  color: var(--color-primary);
  cursor: pointer;
  transition: background-color 0.2s ease;
}

.card-footer:hover {
  background-color: var(--color-primary-light);
}
</style>
