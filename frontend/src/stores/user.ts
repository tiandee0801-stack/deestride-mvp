import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface UserProfile {
  id: number
  userId: number
  injuryDate?: string
  targetSport?: string
  currentStage?: 'protect' | 'recover' | 'strengthen' | 'return'
  latestPainScore?: number
  latestSwellingStatus?: string
  latestInstabilityStatus?: string
  hasOpenRiskTicket: boolean
}

export const useUserStore = defineStore('user', () => {
  const profile = ref<UserProfile | null>(null)
  const todayCheckin = ref<{ date: string; painScore: number; note?: string } | null>(null)
  const stats = ref({
    totalCheckins: 0,
    consecutiveCheckins: 0,
    totalLogs: 0
  })

  function setProfile(newProfile: UserProfile) {
    profile.value = newProfile
  }

  function setTodayCheckin(checkin: typeof todayCheckin.value) {
    todayCheckin.value = checkin
  }

  function setStats(newStats: typeof stats.value) {
    stats.value = newStats
  }

  function clearUserData() {
    profile.value = null
    todayCheckin.value = null
    stats.value = {
      totalCheckins: 0,
      consecutiveCheckins: 0,
      totalLogs: 0
    }
  }

  return {
    profile,
    todayCheckin,
    stats,
    setProfile,
    setTodayCheckin,
    setStats,
    clearUserData
  }
})
