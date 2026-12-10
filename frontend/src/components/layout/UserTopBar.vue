<script setup lang="ts">
import { User } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
</script>

<template>
  <header class="user-top-bar">
    <div class="top-bar-content">
      <div class="top-bar-brand">
        <span class="brand-name">脚踝训练营</span>
      </div>
      <div class="top-bar-user">
        <User :size="20" class="user-avatar" />
        <span class="user-name">{{ authStore.user?.username || '用户' }}</span>
      </div>
    </div>
  </header>
</template>

<style scoped>
.user-top-bar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 56px;
  background-color: #FFFFFF;
  box-shadow: var(--shadow-sm);
  z-index: 100;
}

.top-bar-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 480px;
  height: 100%;
  margin: 0 auto;
  padding: 0 16px;
}

.top-bar-brand {
  display: flex;
  align-items: center;
  gap: 8px;
}

.brand-name {
  font-family: var(--font-rules-font);
  font-size: 16px;
  font-weight: 600;
  color: var(--color-text-heading);
}

.top-bar-user {
  display: flex;
  align-items: center;
  gap: 6px;
}

.user-avatar {
  color: var(--color-text-secondary);
}

.user-name {
  font-size: 14px;
  color: var(--color-text-primary);
}
</style>
