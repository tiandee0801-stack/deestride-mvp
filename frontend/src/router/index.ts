import { createRouter, createWebHashHistory, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { isNativePreview } from '@/native/runtime'
import UserLayout from '@/layouts/UserLayout.vue'
import CoachLayout from '@/layouts/CoachLayout.vue'

const router = createRouter({
  history: isNativePreview ? createWebHashHistory() : createWebHistory(),
  routes: [
    // User routes
    {
      path: '/camps/preview',
      name: 'camp-preview',
      component: () => import('@/views/user/CampsPreviewView.vue')
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/user/LoginView.vue'),
      meta: { guest: true }
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/views/user/RegisterView.vue'),
      meta: { guest: true }
    },
    {
      path: '/',
      component: UserLayout,
      meta: { requiresAuth: true, role: 'user' },
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/user/DashboardView.vue')
        },
        {
          path: 'assessment',
          name: 'assessment',
          component: () => import('@/views/user/AssessmentView.vue')
        },
        {
          path: 'checkin',
          name: 'checkin',
          component: () => import('@/views/user/CheckinView.vue')
        },
        {
          path: 'logs',
          name: 'logs',
          component: () => import('@/views/user/LogsListView.vue')
        },
        {
          path: 'logs/new',
          name: 'logs-new',
          component: () => import('@/views/user/LogNewView.vue')
        },
        {
          path: 'logs/:id',
          name: 'logs-detail',
          component: () => import('@/views/user/LogDetailView.vue')
        },
        {
          path: 'chat',
          name: 'chat',
          component: () => import('@/views/user/ChatView.vue')
        },
        {
          path: 'tickets',
          name: 'tickets',
          component: () => import('@/views/user/TicketsView.vue')
        },
        {
          path: 'profile',
          name: 'profile',
          component: () => import('@/views/user/ProfileView.vue')
        },
        {
          path: 'camps',
          name: 'camps',
          component: () => import('@/views/user/CampsView.vue')
        },
        {
          path: 'training-delivery',
          name: 'training-delivery',
          component: () => import('@/views/user/TrainingDeliveryView.vue')
        },
        {
          path: 'my-assessments',
          name: 'my-assessments',
          component: () => import('@/views/user/MyAssessmentsView.vue')
        },
        {
          path: 'coach-feedback',
          name: 'coach-feedback',
          component: () => import('@/views/user/CoachFeedbackView.vue')
        },
        {
          path: 'training-guidance',
          name: 'training-guidance',
          component: () => import('@/views/user/TrainingGuidanceView.vue')
        }
      ]
    },

    // Coach routes
    {
      path: '/coach/login',
      name: 'coach-login',
      component: () => import('@/views/coach/CoachLoginView.vue'),
      meta: { guest: true }
    },
    { path: '/coach/register', redirect: '/coach/login' },
    {
      path: '/coach',
      component: CoachLayout,
      meta: { requiresAuth: true, role: 'coach' },
      redirect: '/coach/dashboard',
      children: [
        {
          path: 'dashboard',
          name: 'coach-dashboard',
          component: () => import('@/views/coach/CoachDashboardView.vue')
        },
        {
          path: 'users',
          name: 'coach-users',
          component: () => import('@/views/coach/UsersListView.vue')
        },
        {
          path: 'users/:id',
          name: 'coach-user-detail',
          component: () => import('@/views/coach/UserDetailView.vue')
        },
        {
          path: 'tickets',
          name: 'coach-tickets',
          component: () => import('@/views/coach/TicketsListView.vue')
        },
        {
          path: 'tickets/:id',
          name: 'coach-ticket-detail',
          component: () => import('@/views/coach/TicketDetailView.vue')
        },
        {
          path: 'knowledge',
          name: 'coach-knowledge',
          component: () => import('@/views/coach/KnowledgeView.vue')
        }
      ]
    },

    // Catch all
    {
      path: '/:pathMatch(.*)*',
      redirect: '/'
    }
  ]
})

router.beforeEach(async (to) => {
  if (to.name === 'camp-preview') return
  if (isNativePreview) return { name: 'camp-preview', replace: true }

  const authStore = useAuthStore()
  const login = to.meta.role === 'coach' ? '/coach/login' : '/login'
  const next = to.name === 'camps' ? { next: 'camps' } : {}

  try {
    await authStore.restoreSession()
  } catch {
    if (to.meta.requiresAuth) {
      return { path: login, query: { ...next, session: 'unavailable' } }
    }
    return
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) return { path: login, query: next }

  if (to.meta.guest && authStore.isAuthenticated) {
    if (authStore.isCoach) return '/coach/dashboard'
    if (authStore.isLearner) {
      return to.name === 'login' && to.query.next === 'camps' ? { name: 'camps' } : '/'
    }
  }

  if (to.meta.role === 'coach' && !authStore.isCoach) {
    return authStore.isLearner ? '/' : '/coach/login'
  }
  if (to.meta.role === 'user' && !authStore.isLearner) {
    return authStore.isCoach ? '/coach/dashboard' : '/login'
  }
})

export default router
