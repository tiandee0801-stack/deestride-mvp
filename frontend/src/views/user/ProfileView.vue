<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { BackendUser } from '@/api/types'
import StageTag from '@/components/common/StageTag.vue'
import { changePassword, getCurrentUser, getUserStatus, readApiError } from '@/api/users'
import { getCoachReplies } from '@/api/coachReplies'
import { getOptionalUserId } from '@/utils/authUser'
import {
  countUnreadCoachFeedback,
  formatCoachFeedbackUnreadBadge
} from '@/utils/coachFeedbackUnread'
import { ClipboardList, MessageSquare, BookOpen, Key, LogOut, User as UserIcon } from 'lucide-vue-next'

const router = useRouter()
const authStore = useAuthStore()

const backendUser = ref<BackendUser | null>(null)
const userLoading = ref(false)
const userError = ref('')

const stats = ref({
  totalCheckins: 0,
  consecutiveCheckins: 0,
  totalLogs: 0,
  latestPainScore: 0
})

const coachFeedbackUnread = ref(0)
const coachFeedbackUnreadLabel = computed(() =>
  formatCoachFeedbackUnreadBadge(coachFeedbackUnread.value)
)

type StageKey = 'protect' | 'recover' | 'strengthen' | 'return'

function mapStageToTag(stage?: string): StageKey {
  if (!stage) return 'recover'
  if (['protect', 'recover', 'strengthen', 'return'].includes(stage)) return stage as StageKey
  if (stage.includes('保护')) return 'protect'
  if (stage.includes('基础') || stage.includes('恢复')) return 'recover'
  if (stage.includes('强化') || stage.includes('力量')) return 'strengthen'
  if (stage.includes('重返') || stage.includes('回归') || stage.includes('返场')) return 'return'
  return 'recover'
}

const displayName = computed(
  () => backendUser.value?.nickname || authStore.user?.username || '用户'
)

const displayStageText = computed(
  () =>
    backendUser.value?.current_stage ??
    authStore.user?.currentStage ??
    '基础恢复期'
)

const displayStageTag = computed(() => mapStageToTag(displayStageText.value))

onMounted(() => {
  void loadProfileData()
})

onActivated(() => {
  void loadProfileData()
})

async function loadProfileData() {
  userLoading.value = true
  userError.value = ''
  try {
    const [current, userStats] = await Promise.all([getCurrentUser(), getUserStatus()])
    backendUser.value = current
    stats.value = {
      totalCheckins: userStats.total_checkins ?? 0,
      consecutiveCheckins: userStats.consecutive_days ?? 0,
      totalLogs: userStats.total_training_logs ?? 0,
      latestPainScore: userStats.latest_pain_score ?? 0
    }
  } catch (e: unknown) {
    userError.value = readApiError(e, '资料暂时无法加载，请稍后重试')
    backendUser.value = null
  } finally {
    userLoading.value = false
  }
  void loadCoachFeedbackUnread()
}

async function loadCoachFeedbackUnread() {
  const userId = getOptionalUserId(authStore.user)
  if (!userId) {
    coachFeedbackUnread.value = 0
    return
  }
  try {
    const raw = await getCoachReplies({ user_id: userId })
    const list = Array.isArray(raw) ? raw : []
    coachFeedbackUnread.value = countUnreadCoachFeedback(list, userId)
  } catch (e) {
    console.warn('[ProfileView] coach feedback unread check failed', e)
    coachFeedbackUnread.value = 0
  }
}

function goToMyAssessments() {
  router.push('/my-assessments')
}

function goToCoachFeedback() {
  router.push('/coach-feedback')
}

function goToTrainingGuidance() {
  router.push('/training-guidance')
}

const loggingOut = ref(false)
const logoutError = ref('')

async function logout() {
  if (loggingOut.value || !confirm('确定要退出登录吗？')) return
  loggingOut.value = true
  logoutError.value = ''
  try {
    await authStore.logout()
    await router.replace('/login')
  } catch {
    logoutError.value = '退出未完成，请检查网络后重试'
  } finally {
    loggingOut.value = false
  }
}

const showPasswordModal = ref(false)
const pwdCurrent = ref('')
const pwdNew = ref('')
const pwdConfirm = ref('')
const pwdError = ref('')
const pwdSubmitting = ref(false)

function openPasswordModal() {
  showPasswordModal.value = true
  pwdCurrent.value = ''
  pwdNew.value = ''
  pwdConfirm.value = ''
  pwdError.value = ''
  pwdSubmitting.value = false
}

function closePasswordModal() {
  showPasswordModal.value = false
}

function validatePasswordForm(): string | null {
  if (!pwdCurrent.value.trim() || !pwdNew.value || !pwdConfirm.value) {
    return '请填写全部密码字段'
  }
  if (pwdNew.value.length < 6) {
    return '新密码至少 6 位'
  }
  if (pwdNew.value !== pwdConfirm.value) {
    return '两次输入的新密码不一致'
  }
  return null
}

async function submitPasswordChange() {
  pwdError.value = ''
  const validationError = validatePasswordForm()
  if (validationError) {
    pwdError.value = validationError
    return
  }
  pwdSubmitting.value = true
  try {
    await changePassword({
      current_password: pwdCurrent.value,
      new_password: pwdNew.value,
      confirm_password: pwdConfirm.value
    })
    authStore.clearSession()
    await router.replace({ path: '/login', query: { password: 'updated' } })
  } catch (e: unknown) {
    pwdError.value = readApiError(e, '修改失败，请重试')
  } finally {
    pwdSubmitting.value = false
  }
}
</script>

<template>
  <div class="profile-page">
    <div class="prof-shell">
      <!-- 个人 Hero -->
      <section class="prof-hero" aria-labelledby="prof-hero-name">
        <div class="prof-hero-bg" aria-hidden="true" />
        <div class="prof-hero-spot" aria-hidden="true" />

        <div class="prof-hero-inner">
          <div class="prof-hero-top">
            <div class="prof-avatar-ring" aria-hidden="true">
              <div class="prof-avatar">
                <UserIcon :size="30" stroke-width="2.2" />
              </div>
            </div>
            <div class="prof-hero-copy">
              <span class="prof-hero-en">MY CAMP · 脚踝训练营</span>
              <h1 id="prof-hero-name" class="prof-hero-name">
                {{ displayName }}
              </h1>
              <div class="prof-hero-meta">
                <StageTag :stage="displayStageTag" />
              </div>
              <p class="prof-hero-tagline">
                <span>{{ displayStageText }}</span>
                ·
                继续记录训练，稳步回到球场
              </p>
            </div>
          </div>
        </div>
      </section>

      <!-- 数据统计 -->
      <section class="prof-stats" aria-label="训练数据统计">
        <article class="prof-stat-card">
          <span class="prof-stat-k">累计打卡</span>
          <p class="prof-stat-row">
            <span class="prof-stat-num">{{ stats.totalCheckins }}</span>
          </p>
        </article>
        <article class="prof-stat-card">
          <span class="prof-stat-k">连续打卡</span>
          <p class="prof-stat-row">
            <span class="prof-stat-num">{{ stats.consecutiveCheckins }}</span>
          </p>
        </article>
        <article class="prof-stat-card">
          <span class="prof-stat-k">训练日志</span>
          <p class="prof-stat-row">
            <span class="prof-stat-num">{{ stats.totalLogs }}</span>
          </p>
        </article>
      </section>

      <p v-if="userError" role="alert">{{ userError }}</p>

      <!-- 我的服务 -->
      <section class="prof-block" aria-labelledby="prof-svc-heading">
        <h2 id="prof-svc-heading" class="prof-block-title">我的服务</h2>
        <div class="prof-panel">
          <button type="button" class="prof-menu-item" @click="router.push('/camps')">
            <span class="prof-icon-wrap" aria-hidden="true">
              <ClipboardList :size="20" stroke-width="2.2" />
            </span>
            <span class="prof-menu-body">
              <span class="prof-menu-label">我的训练营</span>
              <span class="prof-menu-sub">提交筛查资料，查看营别状态和进阶申请</span>
            </span>
          </button>

          <button
            type="button"
            class="prof-menu-item"
            @click="goToMyAssessments"
          >
            <span class="prof-icon-wrap" aria-hidden="true">
              <ClipboardList :size="20" stroke-width="2.2" />
            </span>
            <span class="prof-menu-body">
              <span class="prof-menu-label">我的自测表</span>
              <span class="prof-menu-sub">查看最近一次自测结果与历史记录</span>
            </span>
            <span class="prof-menu-arrow" aria-hidden="true">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M9 6l6 6-6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
          </button>

          <button
            type="button"
            class="prof-menu-item"
            @click="goToCoachFeedback"
          >
            <span class="prof-icon-wrap" aria-hidden="true">
              <MessageSquare :size="20" stroke-width="2.2" />
            </span>
            <span class="prof-menu-body">
              <span class="service-title-with-badge prof-menu-label">
                教练反馈
                <span
                  v-if="coachFeedbackUnread > 0"
                  class="coach-feedback-unread-badge coach-feedback-unread-badge--title"
                  :aria-label="`未读教练反馈 ${coachFeedbackUnreadLabel}`"
                >{{ coachFeedbackUnreadLabel }}</span>
              </span>
              <span class="prof-menu-sub">查看教练给你的训练建议和风险提醒</span>
            </span>
            <span class="prof-menu-arrow" aria-hidden="true">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M9 6l6 6-6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
          </button>

          <button
            type="button"
            class="prof-menu-item"
            @click="goToTrainingGuidance"
          >
            <span class="prof-icon-wrap" aria-hidden="true">
              <BookOpen :size="20" stroke-width="2.2" />
            </span>
            <span class="prof-menu-body">
              <span class="prof-menu-label">训练指导</span>
              <span class="prof-menu-sub">查看当前阶段的训练安排和注意事项</span>
            </span>
            <span class="prof-menu-arrow" aria-hidden="true">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M9 6l6 6-6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
          </button>
        </div>
      </section>

      <!-- 账号设置 -->
      <section class="prof-block" aria-labelledby="prof-acct-heading">
        <h2 id="prof-acct-heading" class="prof-block-title">账号设置</h2>
        <div class="prof-panel">
          <button type="button" class="prof-menu-item" @click="openPasswordModal">
            <span class="prof-icon-wrap" aria-hidden="true">
              <Key :size="20" stroke-width="2.2" />
            </span>
            <span class="prof-menu-body">
              <span class="prof-menu-label">修改密码</span>
            </span>
            <span class="prof-menu-arrow" aria-hidden="true">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M9 6l6 6-6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
          </button>
        </div>
      </section>

      <p v-if="logoutError" role="alert">{{ logoutError }}</p>
      <button type="button" class="prof-logout" :disabled="loggingOut" @click="logout">
        <LogOut :size="20" stroke-width="2.2" aria-hidden="true" />
        退出登录
      </button>
    </div>

    <!-- 修改密码弹窗 -->
    <div
      v-if="showPasswordModal"
      class="prof-pwd-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="prof-pwd-title"
      @click="closePasswordModal"
    >
      <div class="prof-pwd-modal" @click.stop>
        <div class="prof-pwd-head">
          <h3 id="prof-pwd-title" class="prof-pwd-title">修改密码</h3>
          <button
            type="button"
            class="prof-pwd-close"
            aria-label="关闭"
            @click="closePasswordModal"
          >
            ×
          </button>
        </div>

        <form class="prof-pwd-body" @submit.prevent="submitPasswordChange">
          <p v-if="pwdError" class="prof-pwd-error" role="alert">
            {{ pwdError }}
          </p>

          <label class="prof-pwd-field">
            <span class="prof-pwd-label">当前密码</span>
            <input
              v-model="pwdCurrent"
              type="password"
              class="prof-pwd-input"
              autocomplete="current-password"
              :disabled="pwdSubmitting"
            />
          </label>

          <label class="prof-pwd-field">
            <span class="prof-pwd-label">新密码</span>
            <input
              v-model="pwdNew"
              type="password"
              class="prof-pwd-input"
              autocomplete="new-password"
              :disabled="pwdSubmitting"
            />
          </label>

          <label class="prof-pwd-field">
            <span class="prof-pwd-label">确认新密码</span>
            <input
              v-model="pwdConfirm"
              type="password"
              class="prof-pwd-input"
              autocomplete="new-password"
              :disabled="pwdSubmitting"
            />
          </label>

          <div class="prof-pwd-foot">
            <button
              type="button"
              class="prof-pwd-btn prof-pwd-btn-ghost"
              :disabled="pwdSubmitting"
              @click="closePasswordModal"
            >
              取消
            </button>
            <button
              type="submit"
              class="prof-pwd-btn prof-pwd-btn-primary"
              :disabled="pwdSubmitting"
            >
              {{ pwdSubmitting ? '提交中…' : '确认修改' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.profile-page {
  width: 100%;
  max-width: 100%;
  overflow-x: hidden;
  box-sizing: border-box;
  min-height: 100%;
  background-color: #070a07;
  background-image: radial-gradient(
      120% 70% at 50% -15%,
      rgba(22, 101, 52, 0.22) 0%,
      transparent 52%
    ),
    radial-gradient(
      90% 55% at 100% 40%,
      rgba(193, 242, 77, 0.06) 0%,
      transparent 45%
    ),
    radial-gradient(
      70% 50% at 0% 80%,
      rgba(15, 118, 110, 0.12) 0%,
      transparent 50%
    ),
    linear-gradient(180deg, #0b100b 0%, #070a07 42%, #10150f 100%);
}

.prof-shell {
  width: 100%;
  max-width: min(920px, 100%);
  margin: 0 auto;
  padding: clamp(14px, 2.4vw, 24px) clamp(12px, 2.6vw, 24px)
    clamp(100px, 16vh, 128px);
  box-sizing: border-box;
}

/* —— Hero —— */
.prof-hero {
  position: relative;
  overflow: hidden;
  border-radius: 26px;
  margin-bottom: clamp(14px, 2.2vw, 20px);
  padding: clamp(20px, 3.2vw, 32px) clamp(16px, 2.8vw, 28px);
  color: var(--color-white-cloud, #f4f4f0);
  box-shadow: 0 28px 60px -24px rgba(0, 0, 0, 0.75),
    0 0 0 1px rgba(193, 242, 77, 0.18),
    0 0 48px -20px rgba(193, 242, 77, 0.12);
}

.prof-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(145deg, #0a120c 0%, #0d1812 42%, #050805 100%);
}

.prof-hero-spot {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(
      70% 55% at 88% 0%,
      rgba(193, 242, 77, 0.2),
      transparent 55%
    ),
    radial-gradient(
      55% 45% at 0% 100%,
      rgba(15, 118, 110, 0.22),
      transparent 55%
    );
  pointer-events: none;
}

.prof-hero-inner {
  position: relative;
  z-index: 1;
}

.prof-hero-top {
  display: flex;
  align-items: flex-start;
  gap: clamp(14px, 3vw, 22px);
}

.prof-avatar-ring {
  flex-shrink: 0;
  padding: 3px;
  border-radius: 999px;
  background: linear-gradient(
    145deg,
    rgba(193, 242, 77, 0.55),
    rgba(22, 101, 52, 0.65)
  );
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.08),
    0 12px 32px -12px rgba(0, 0, 0, 0.65);
}

.prof-avatar {
  width: clamp(72px, 16vw, 88px);
  height: clamp(72px, 16vw, 88px);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(
    circle at 30% 25%,
    rgba(255, 255, 255, 0.14),
    rgba(12, 28, 18, 0.92) 52%
  );
  color: rgba(220, 252, 231, 0.95);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.06);
}

.prof-hero-copy {
  min-width: 0;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.prof-hero-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(167, 211, 167, 0.55);
}

.prof-hero-name {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(28px, 5.5vw, 40px);
  font-weight: 900;
  letter-spacing: -0.03em;
  line-height: 1.05;
  color: var(--color-sport-lime, #c1f24d);
  text-shadow: 0 0 36px rgba(193, 242, 77, 0.32),
    0 2px 0 rgba(0, 0, 0, 0.35);
  word-break: break-word;
}

.prof-hero-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

/* Hero 上阶段标签：统一为训练营绿系胶囊，与各阶段可读性兼顾 */
.prof-hero :deep(.stage-tag) {
  height: auto;
  min-height: 28px;
  padding: 6px 14px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.02em;
  border-radius: 999px;
  border: 1px solid rgba(193, 242, 77, 0.45);
  background: rgba(22, 101, 52, 0.45);
  color: #dcfce7;
  box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.2);
  backdrop-filter: blur(8px);
}

.prof-hero :deep(.stage-protect) {
  border-color: rgba(252, 211, 77, 0.45);
  background: rgba(120, 53, 15, 0.35);
  color: #fef3c7;
}

.prof-hero :deep(.stage-recover),
.prof-hero :deep(.stage-strengthen),
.prof-hero :deep(.stage-return) {
  border-color: rgba(193, 242, 77, 0.5);
  background: rgba(21, 83, 45, 0.55);
  color: #ecfccb;
}

.prof-hero-tagline {
  margin: 4px 0 0;
  max-width: 22em;
  font-family: var(--font-cn-display);
  font-size: clamp(13px, 1.35vw, 15px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(220, 231, 210, 0.82);
}

/* —— 统计卡 —— */
.prof-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(10px, 1.8vw, 14px);
  margin-bottom: clamp(14px, 2.2vw, 20px);
}

@media (max-width: 520px) {
  .prof-stats {
    grid-template-columns: 1fr;
  }
}

.prof-stat-card {
  position: relative;
  border-radius: 22px;
  padding: clamp(14px, 2vw, 18px) clamp(12px, 1.8vw, 14px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 48px -24px rgba(0, 0, 0, 0.5),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  overflow: hidden;
}

.prof-stat-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  border-radius: 3px 0 0 3px;
  background: linear-gradient(180deg, #c1f24d 0%, #166534 100%);
  opacity: 0.85;
}

.prof-stat-k {
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.48);
  padding-left: 6px;
}

.prof-stat-row {
  margin: 0;
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 8px;
  padding-left: 6px;
  line-height: 1;
}

.prof-stat-num {
  font-family: var(--font-cn-display);
  font-size: clamp(30px, 5.2vw, 42px);
  font-weight: 900;
  letter-spacing: -0.03em;
  color: #14532d;
  background: linear-gradient(180deg, #166534 0%, #14532d 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
}

/* —— 菜单区块 —— */
.prof-block {
  margin-bottom: clamp(12px, 2vw, 16px);
}

.prof-block-title {
  margin: 0 0 8px 2px;
  font-family: var(--font-cn-display);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(193, 242, 77, 0.55);
}

.prof-panel {
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.52),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  overflow: hidden;
}

.prof-menu-item {
  display: flex;
  align-items: center;
  width: 100%;
  gap: 12px;
  padding: clamp(14px, 2.2vw, 18px) clamp(14px, 2vw, 18px);
  text-align: left;
  border: none;
  border-bottom: 1px solid rgba(22, 101, 52, 0.08);
  background: transparent;
  cursor: pointer;
  transition: background-color 0.2s ease, box-shadow 0.2s ease;
  box-sizing: border-box;
}

.prof-menu-item:last-child {
  border-bottom: none;
}

.prof-menu-item:hover {
  background: rgba(22, 101, 52, 0.04);
}

.prof-menu-item:active {
  background: rgba(22, 101, 52, 0.07);
}

.prof-icon-wrap {
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(220, 252, 231, 0.95);
  color: #166534;
  box-shadow: inset 0 0 0 1px rgba(34, 197, 94, 0.18);
}

.prof-menu-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}


.prof-menu-label {
  font-family: var(--font-cn-display);
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.01em;
  color: #0f172a;
}

.prof-menu-sub {
  font-size: 13px;
  line-height: 1.45;
  font-weight: 500;
  color: rgba(51, 65, 85, 0.72);
}

.prof-menu-arrow {
  flex-shrink: 0;
  color: rgba(22, 101, 52, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: color 0.2s ease, transform 0.2s ease;
}

.prof-menu-item:hover .prof-menu-arrow {
  color: rgba(22, 101, 52, 0.65);
  transform: translateX(2px);
}

/* —— 退出 —— */
.prof-logout {
  width: 100%;
  margin-top: clamp(8px, 1.5vw, 14px);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 14px 18px;
  border-radius: 18px;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  border: 1px solid rgba(193, 242, 77, 0.22);
  background: rgba(8, 12, 9, 0.55);
  color: rgba(235, 245, 220, 0.92);
  backdrop-filter: blur(8px);
  transition: border-color 0.2s ease, background 0.2s ease, color 0.2s ease;
}

.prof-logout:hover {
  border-color: rgba(193, 242, 77, 0.45);
  background: rgba(15, 24, 18, 0.75);
  color: #ecfccb;
}

@media (prefers-reduced-motion: reduce) {
  .prof-menu-item:hover .prof-menu-arrow {
    transform: none;
  }
}

/* —— 修改密码弹窗 —— */
.prof-pwd-overlay {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(4, 8, 6, 0.62);
  backdrop-filter: blur(6px);
}

.prof-pwd-modal {
  width: min(420px, 100%);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 28px 64px -24px rgba(0, 0, 0, 0.55),
    0 0 0 1px rgba(20, 20, 20, 0.06);
  overflow: hidden;
}

.prof-pwd-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 20px 12px;
  border-bottom: 1px solid rgba(22, 101, 52, 0.08);
}

.prof-pwd-title {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: 18px;
  font-weight: 800;
  color: #0f172a;
}

.prof-pwd-close {
  width: 32px;
  height: 32px;
  border: none;
  border-radius: 999px;
  background: rgba(22, 101, 52, 0.06);
  color: rgba(15, 23, 42, 0.65);
  font-size: 22px;
  line-height: 1;
  cursor: pointer;
}

.prof-pwd-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px 20px 20px;
}

.prof-pwd-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.prof-pwd-label {
  font-size: 13px;
  font-weight: 700;
  color: rgba(15, 23, 42, 0.72);
}

.prof-pwd-input {
  width: 100%;
  box-sizing: border-box;
  padding: 11px 14px;
  border-radius: 12px;
  border: 1px solid rgba(22, 101, 52, 0.18);
  font-size: 15px;
  color: #0f172a;
  background: #fff;
}

.prof-pwd-input:focus {
  outline: none;
  border-color: rgba(22, 101, 52, 0.45);
  box-shadow: 0 0 0 3px rgba(193, 242, 77, 0.25);
}

.prof-pwd-input:disabled {
  opacity: 0.65;
}

.prof-pwd-error {
  margin: 0;
  padding: 10px 12px;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #991b1b;
  background: rgba(254, 226, 226, 0.85);
}

.prof-pwd-success {
  margin: 0;
  padding: 10px 12px;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #166534;
  background: rgba(220, 252, 231, 0.9);
}

.prof-pwd-foot {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 4px;
}

.prof-pwd-btn {
  min-width: 88px;
  padding: 10px 16px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  border: 1px solid transparent;
}

.prof-pwd-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.prof-pwd-btn-ghost {
  background: transparent;
  border-color: rgba(22, 101, 52, 0.18);
  color: rgba(15, 23, 42, 0.72);
}

.prof-pwd-btn-primary {
  background: linear-gradient(180deg, #166534 0%, #14532d 100%);
  color: #ecfccb;
  border-color: rgba(193, 242, 77, 0.35);
}
</style>
