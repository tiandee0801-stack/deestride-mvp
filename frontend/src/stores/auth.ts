import { isAxiosError } from 'axios'
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getCurrentSessionUser, logoutUser } from '@/api/users'
import type { User } from '@/api/types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  let checked = false
  let pending: Promise<void> | undefined

  const isAuthenticated = computed(() => user.value !== null)
  const isCoach = computed(() => user.value?.role === 'coach')
  const isLearner = computed(() => user.value?.role === 'student' || user.value?.role === 'user')

  function clearSession() {
    user.value = null
    checked = true
  }

  function restoreSession(force = false): Promise<void> {
    if (pending) return pending
    if (checked && !force) return Promise.resolve()
    pending = (async () => {
      try {
        user.value = await getCurrentSessionUser()
        checked = true
      } catch (error) {
        if (isAxiosError(error) && error.response?.status === 401) {
          clearSession()
        } else {
          checked = false
          throw error
        }
      } finally {
        pending = undefined
      }
    })()
    return pending
  }

  async function logout() {
    await logoutUser()
    clearSession()
  }

  return {
    user,
    isAuthenticated,
    isCoach,
    isLearner,
    clearSession,
    restoreSession,
    logout
  }
})
