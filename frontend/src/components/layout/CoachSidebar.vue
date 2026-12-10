<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const navItems = [
  { path: '/coach/dashboard', label: '工作台' },
  { path: '/coach/users', label: '用户管理' },
  { path: '/coach/tickets', label: '工单管理' },
  { path: '/coach/knowledge', label: '知识库' }
]

function isActive(path: string) {
  return route.path === path || route.path.startsWith(path + '/')
}

function navigate(path: string) {
  router.push(path)
}

const loggingOut = ref(false)
const logoutError = ref('')

async function logout() {
  if (loggingOut.value) return
  loggingOut.value = true
  logoutError.value = ''
  try {
    await authStore.logout()
    await router.replace('/coach/login')
  } catch {
    logoutError.value = '退出未完成，请重试'
  } finally {
    loggingOut.value = false
  }
}
</script>

<template>
  <aside class="cs-sidebar" aria-label="教练后台导航">
    <div class="cs-header">
      <span class="cs-brand-mark" aria-hidden="true">
        <span class="cs-brand-mark-inner">AC</span>
      </span>
      <div class="cs-brand-text">
        <span class="cs-brand-name">脚踝训练营</span>
        <span class="cs-brand-sub">COACH · DASHBOARD</span>
      </div>
    </div>

    <nav class="cs-nav">
      <button
        v-for="item in navItems"
        :key="item.path"
        class="cs-nav-item"
        :class="{ 'is-active': isActive(item.path) }"
        type="button"
        @click="navigate(item.path)"
      >
        <span class="cs-nav-label">{{ item.label }}</span>
      </button>
    </nav>

    <div class="cs-footer">
      <div class="cs-user-block">
        <span class="cs-user-avatar" aria-hidden="true">
          {{ (authStore.user?.username || '教').charAt(0) }}
        </span>
        <div class="cs-user-info">
          <span class="cs-user-name">{{ authStore.user?.username || '教练' }}</span>
          <span class="cs-user-role">Coach</span>
        </div>
      </div>
      <p v-if="logoutError" role="alert">{{ logoutError }}</p>
      <button :disabled="loggingOut" class="cs-logout-btn" type="button" @click="logout" title="退出登录">
        <span class="cs-logout-icon" aria-hidden="true">←</span>
        <span class="cs-logout-label">退出登录</span>
      </button>
    </div>
  </aside>
</template>

<style scoped>
.cs-sidebar {
  --cs-bg: rgba(13, 17, 35, 0.88);
  --cs-border: rgba(148, 163, 184, 0.14);
  --cs-blur: blur(20px) saturate(150%);
  --cs-text: #e2e8f0;
  --cs-muted: #64748b;
  --cs-active-bg: rgba(99, 102, 241, 0.24);
  --cs-active-border: rgba(129, 140, 248, 0.5);
  --cs-active-text: #e0e7ff;
  --cs-hover-bg: rgba(148, 163, 184, 0.09);
  --cs-accent: #818cf8;

  position: fixed;
  top: 0;
  left: 0;
  width: var(--coach-sidebar-width);
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--cs-bg);
  -webkit-backdrop-filter: var(--cs-blur);
  backdrop-filter: var(--cs-blur);
  border-right: 1px solid var(--cs-border);
  color: var(--cs-text);
  font-family: inherit;
  z-index: 100;
  overflow: hidden;
}

.cs-header {
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: var(--coach-topbar-height);
  padding: 0 22px;
  border-bottom: 1px solid var(--cs-border);
  flex-shrink: 0;
  box-sizing: border-box;
}

.cs-brand-mark {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  flex-shrink: 0;
  background: linear-gradient(135deg, #6366f1 0%, #38bdf8 55%, #818cf8 100%);
  box-shadow: 0 0 20px rgba(99, 102, 241, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
}

.cs-brand-mark-inner {
  font-size: 15px;
  font-weight: 800;
  letter-spacing: -0.04em;
  color: #fff;
  line-height: 1;
}

.cs-brand-text {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  flex: 1;
}

.cs-brand-name {
  font-size: 22px;
  font-weight: 800;
  color: #f8fafc;
  letter-spacing: 0.02em;
  line-height: 1.2;
  white-space: nowrap;
}

.cs-brand-sub {
  font-size: 11px;
  font-weight: 600;
  color: var(--cs-accent);
  letter-spacing: 0.1em;
  text-transform: uppercase;
  opacity: 0.75;
  white-space: nowrap;
}

.cs-nav {
  flex: 1;
  padding: 20px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
}

.cs-nav-item {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 56px;
  padding: 0 20px;
  border-radius: 14px;
  border: 1px solid transparent;
  color: rgba(226, 232, 240, 0.78);
  text-align: left;
  font-family: inherit;
  transition: background 0.18s ease, color 0.18s ease, border-color 0.18s ease;
}

.cs-nav-item:hover {
  background: var(--cs-hover-bg);
  color: var(--cs-text);
}

.cs-nav-item.is-active {
  background: var(--cs-active-bg);
  border-color: var(--cs-active-border);
  color: var(--cs-active-text);
  font-weight: 700;
}

.cs-nav-label {
  font-size: 18px;
  letter-spacing: 0.02em;
  line-height: 1.25;
}

.cs-footer {
  padding: 16px;
  border-top: 1px solid var(--cs-border);
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex-shrink: 0;
}

.cs-user-block {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  background: rgba(148, 163, 184, 0.08);
  border: 1px solid var(--cs-border);
  border-radius: 14px;
}

.cs-user-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: linear-gradient(135deg, #6366f1, #38bdf8);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 700;
  color: #fff;
  flex-shrink: 0;
}

.cs-user-info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  flex: 1;
}

.cs-user-name {
  font-size: 15px;
  font-weight: 600;
  color: #f1f5f9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cs-user-role {
  font-size: 11px;
  color: var(--cs-muted);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.cs-logout-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  width: 100%;
  height: 42px;
  font-family: inherit;
  font-size: 14px;
  color: rgba(148, 163, 184, 0.8);
  border: 1px solid transparent;
  border-radius: 12px;
  transition: background 0.16s ease, color 0.16s ease, border-color 0.16s ease;
}

.cs-logout-btn:hover {
  background: rgba(251, 113, 133, 0.12);
  border-color: rgba(251, 113, 133, 0.28);
  color: #fda4af;
}

.cs-logout-icon {
  font-size: 14px;
  line-height: 1;
}

@media (max-width: 1024px) {
  .cs-brand-text,
  .cs-nav-label,
  .cs-user-info,
  .cs-logout-label {
    display: none;
  }

  .cs-header {
    justify-content: center;
    padding: 0;
  }

  .cs-nav-item {
    justify-content: center;
    padding: 0;
    min-height: 52px;
  }

  .cs-user-block {
    justify-content: center;
    padding: 10px;
  }
}

@media (max-width: 640px) {
  .cs-sidebar {
    display: none;
  }
}
</style>
