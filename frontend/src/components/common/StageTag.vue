<script setup lang="ts">
defineProps<{
  stage: 'protect' | 'recover' | 'strengthen' | 'return'
}>()

const stageMap = {
  protect: { label: '保护期', class: 'stage-protect' },
  recover: { label: '恢复期', class: 'stage-recover' },
  strengthen: { label: '强化期', class: 'stage-strengthen' },
  return: { label: '重返期', class: 'stage-return' }
}
</script>

<template>
  <span class="stage-tag" :class="stageMap[stage].class">
    {{ stageMap[stage].label }}
  </span>
</template>

<style scoped>
.stage-tag {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 4px 8px;
  font-size: 12px;
  font-weight: 600;
  border-radius: 9999px;
  white-space: nowrap;
}

.stage-protect {
  background-color: #FEF3C7;
  color: #D97706;
}

.stage-recover {
  background-color: #E6F7F6;
  color: #0EA5A0;
}

.stage-strengthen {
  background-color: #DBEAFE;
  color: #2563EB;
}

.stage-return {
  background-color: #DCFCE7;
  color: #16A34A;
}
</style>
