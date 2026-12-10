<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const navItems = [
  { path: '/', icon: '🏠', label: '首页' },
  { path: '/checkin', icon: '✓', label: '打卡' },
  { path: '/logs', icon: '📝', label: '日志' },
  { path: '/chat', icon: '💬', label: '问答' },
  { path: '/profile', icon: '👤', label: '我的' }
]

function isActive(path: string) {
  if (path === '/') return route.path === '/'
  return route.path.startsWith(path)
}

function navigate(path: string) {
  router.push(path)
}
</script>

<template>
  <nav class="user-bottom-nav">
    <button
      v-for="item in navItems"
      :key="item.path"
      class="nav-item"
      :class="{ active: isActive(item.path) }"
      @click="navigate(item.path)"
    >
      <span class="nav-icon">{{ item.icon }}</span>
      <span class="nav-label">{{ item.label }}</span>
    </button>
  </nav>
</template>

<style scoped>
.user-bottom-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  height: 56px;
  display: flex;
  background-color: #FFFFFF;
  box-shadow: 0 -1px 4px rgba(0, 0, 0, 0.05);
  z-index: 100;
}

.nav-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  color: #6B7280;
  transition: color 0.2s ease;
}

.nav-item.active {
  color: var(--color-primary);
}

.nav-icon {
  font-size: 24px;
}

.nav-label {
  font-size: 11px;
}
</style>
