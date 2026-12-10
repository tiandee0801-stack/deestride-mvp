<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{
  title?: string
}>()

const route = useRoute()
const authStore = useAuthStore()

const breadcrumbs = computed(() => {
  const crumbs: { label: string; path?: string }[] = [
    { label: '工作台', path: '/coach/dashboard' }
  ]

  if (route.path.startsWith('/coach/users')) {
    crumbs.push({ label: '用户管理', path: '/coach/users' })
    if (route.params.id) {
      crumbs.push({ label: '用户详情' })
    }
  } else if (route.path.startsWith('/coach/tickets')) {
    crumbs.push({ label: '工单管理', path: '/coach/tickets' })
    if (route.params.id) {
      crumbs.push({ label: '工单详情' })
    }
  } else if (route.path === '/coach/knowledge') {
    crumbs.push({ label: '知识库管理' })
  }

  return crumbs
})

const pageTitle = computed(() => {
  if (props.title) return props.title
  return breadcrumbs.value[breadcrumbs.value.length - 1]?.label ?? '工作台'
})

const showTrail = computed(() => breadcrumbs.value.length > 1)

const userInitial = computed(() => {
  const name = authStore.user?.username || '教'
  return name.charAt(0).toUpperCase()
})
</script>

<template>
  <header class="ctb-bar" aria-label="顶部导航">
    <div class="ctb-inner">
      <div class="ctb-left">
        <nav v-if="showTrail" class="ctb-trail" aria-label="面包屑">
          <template v-for="(crumb, index) in breadcrumbs" :key="index">
            <span v-if="index > 0" class="ctb-sep" aria-hidden="true">/</span>
            <router-link
              v-if="crumb.path && index < breadcrumbs.length - 1"
              :to="crumb.path"
              class="ctb-crumb-link"
            >
              {{ crumb.label }}
            </router-link>
          </template>
        </nav>
        <h1 class="ctb-page-title">{{ pageTitle }}</h1>
      </div>

      <div class="ctb-user">
        <span class="ctb-user-avatar" aria-hidden="true">{{ userInitial }}</span>
        <span class="ctb-user-name">{{ authStore.user?.username || '教练' }}</span>
      </div>
    </div>
  </header>
</template>

<style scoped>
.ctb-bar {
  position: fixed;
  top: 0;
  left: var(--coach-sidebar-width);
  right: 0;
  height: var(--coach-topbar-height);
  background: rgba(13, 17, 35, 0.82);
  -webkit-backdrop-filter: blur(20px) saturate(150%);
  backdrop-filter: blur(20px) saturate(150%);
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  box-shadow: 0 4px 24px -8px rgba(0, 0, 0, 0.35);
  z-index: 50;
  font-family: inherit;
}

.ctb-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 100%;
  padding: 0 40px;
  box-sizing: border-box;
}

.ctb-left {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  min-width: 0;
}

.ctb-trail {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-family: inherit;
}

.ctb-sep {
  color: rgba(100, 116, 139, 0.55);
  font-size: 12px;
}

.ctb-crumb-link {
  color: #64748b;
  text-decoration: none;
  font-family: inherit;
  transition: color 0.15s ease;
}

.ctb-crumb-link:hover {
  color: #94a3b8;
}

.ctb-page-title {
  font-family: inherit;
  font-size: 28px;
  font-weight: 800;
  color: #f8fafc;
  letter-spacing: -0.02em;
  line-height: 1.15;
  margin: 0;
}

.ctb-user {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 16px 8px 8px;
  background: rgba(148, 163, 184, 0.06);
  border: 1px solid rgba(148, 163, 184, 0.12);
  border-radius: 999px;
  flex-shrink: 0;
}

.ctb-user-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: linear-gradient(135deg, #6366f1 0%, #38bdf8 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
  font-weight: 700;
  color: #fff;
  flex-shrink: 0;
}

.ctb-user-name {
  font-size: 15px;
  color: #cbd5e1;
  font-weight: 600;
  padding-right: 4px;
}

@media (max-width: 1024px) {
  .ctb-page-title {
    font-size: 22px;
  }

  .ctb-inner {
    padding: 0 20px;
  }
}

@media (max-width: 640px) {
  .ctb-user-name {
    display: none;
  }

  .ctb-page-title {
    font-size: 20px;
  }
}
</style>
