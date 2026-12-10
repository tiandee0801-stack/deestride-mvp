<script setup lang="ts">
defineProps<{
  lines?: number
  type?: 'text' | 'card' | 'list'
}>()
</script>

<template>
  <div class="loading-skeleton" :class="`skeleton-${type || 'text'}`">
    <template v-if="type === 'card'">
      <div class="skeleton-line title"></div>
      <div class="skeleton-line"></div>
      <div class="skeleton-line short"></div>
    </template>
    <template v-else-if="type === 'list'">
      <div v-for="i in (lines || 3)" :key="i" class="skeleton-item">
        <div class="skeleton-line"></div>
      </div>
    </template>
    <template v-else>
      <div v-for="i in (lines || 3)" :key="i" class="skeleton-line" :class="{ short: i === lines }"></div>
    </template>
  </div>
</template>

<style scoped>
.loading-skeleton {
  padding: 16px;
}

.skeleton-line {
  height: 14px;
  background: linear-gradient(90deg, #E5E7EB 0px, #f0f0f0 40px, #E5E7EB 80px);
  background-size: 200px 100%;
  animation: skeleton-loading 1.5s ease-in-out infinite;
  border-radius: 4px;
  margin-bottom: 12px;
}

.skeleton-line.title {
  width: 60%;
  height: 20px;
  margin-bottom: 16px;
}

.skeleton-line.short {
  width: 40%;
}

.skeleton-item {
  padding: 12px 0;
  border-bottom: 1px solid #E5E7EB;
}

.skeleton-item:last-child {
  border-bottom: none;
}

@keyframes skeleton-loading {
  0% {
    background-position: -200px 0;
  }
  100% {
    background-position: calc(200px + 100%) 0;
  }
}
</style>
