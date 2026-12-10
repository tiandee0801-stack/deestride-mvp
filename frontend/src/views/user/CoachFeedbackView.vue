<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import RiskBadge from '@/components/common/RiskBadge.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { getCoachReplies } from '@/api/coachReplies'
import { useAuthStore } from '@/stores/auth'
import { getOptionalUserId } from '@/utils/authUser'
import { markCoachFeedbackAsRead } from '@/utils/coachFeedbackUnread'
import { ChevronLeft, MessageSquare, Inbox } from 'lucide-vue-next'

const router = useRouter()
const authStore = useAuthStore()

const loading = ref(true)

/** 与模板展示字段对齐的教练回复视图模型 */
interface CoachFeedbackDisplay {
  id: number
  userId: number
  title: string
  description: string
  coachName: string
  relatedType: string
  relatedId: number
  status: 'replied'
  riskLevel: 'high' | 'medium' | 'low'
  createdAt: string
  updatedAt: string
}

function mapTitleFromRelatedType(relatedType: string): string {
  if (relatedType === 'risk_ticket') return '风险反馈'
  if (relatedType === 'training_log') return '训练日志反馈'
  return '教练反馈'
}

function mapRiskFromRelatedType(relatedType: string): CoachFeedbackDisplay['riskLevel'] {
  if (relatedType === 'risk_ticket') return 'medium'
  return 'low'
}

function mapBackendCoachReply(row: Record<string, unknown>): CoachFeedbackDisplay {
  const relatedType = String(row.related_type ?? '')
  const createdAt =
    typeof row.created_at === 'string'
      ? row.created_at
      : String(row.created_at ?? '')

  return {
    id: Number(row.id ?? 0),
    userId: Number(row.user_id ?? 1),
    title: mapTitleFromRelatedType(relatedType),
    description: String(row.content ?? ''),
    coachName: String(row.coach_name ?? ''),
    relatedType,
    relatedId: Number(row.related_id ?? 0),
    status: 'replied',
    riskLevel: mapRiskFromRelatedType(relatedType),
    createdAt,
    updatedAt: createdAt
  }
}

const allItems = ref<CoachFeedbackDisplay[]>([])

const latestFeedback = computed(() => allItems.value[0] || null)
const earlierFeedbacks = computed(() => allItems.value.slice(1))

onMounted(async () => {
  try {
    const userId = getOptionalUserId(authStore.user)
    if (!userId) {
      allItems.value = []
      return
    }
    const raw = await getCoachReplies({ user_id: userId })
    const list = Array.isArray(raw) ? raw : []
    const mapped = list.map((row) => mapBackendCoachReply(row as Record<string, unknown>))
    mapped.sort(
      (a, b) =>
        new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
    )
    allItems.value = mapped
    markCoachFeedbackAsRead(userId, list)
  } catch (e) {
    console.error('[CoachFeedbackView] getCoachReplies failed', e)
    allItems.value = []
  } finally {
    loading.value = false
  }
})

function formatDateTime(dateStr: string): string {
  const d = new Date(dateStr)
  const date = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  const time = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  return `${date} ${time}`
}

function goBack() {
  router.push('/profile')
}
</script>

<template>
  <div class="cfb-page">
    <div class="cfb-shell">
      <button type="button" class="cfb-back" @click="goBack">
        <ChevronLeft :size="18" stroke-width="2.2" aria-hidden="true" />
        返回我的
      </button>

      <header class="cfb-hero" aria-labelledby="cfb-hero-title">
        <div class="cfb-hero-bg" aria-hidden="true" />
        <div class="cfb-hero-spot" aria-hidden="true" />
        <div class="cfb-hero-inner">
          <span class="cfb-hero-en">COACH FEEDBACK · 训练沟通</span>
          <h1 id="cfb-hero-title" class="cfb-hero-title">教练反馈</h1>
          <p class="cfb-hero-sub">
            查看教练给你的训练建议和风险提醒
          </p>
        </div>
      </header>

      <div class="cfb-tip" role="note">
        <span class="cfb-tip-icon" aria-hidden="true">
          <MessageSquare :size="18" stroke-width="2.2" />
        </span>
        <p class="cfb-tip-text">
          完成打卡、上传训练日志或视频后，教练会在这里给你反馈。
        </p>
      </div>

      <div v-if="loading" class="cfb-skeleton-card">
        <LoadingSkeleton type="card" />
      </div>

      <template v-else>
        <section v-if="latestFeedback" class="cfb-block" aria-labelledby="cfb-latest-heading">
          <h2 id="cfb-latest-heading" class="cfb-block-title">最近一次反馈</h2>
          <article class="cfb-card cfb-card--featured">
            <div class="cfb-card-head">
              <div>
                <span class="cfb-card-k">回复时间</span>
                <p class="cfb-card-time">{{ formatDateTime(latestFeedback.updatedAt) }}</p>
              </div>
              <RiskBadge :level="latestFeedback.riskLevel" />
            </div>
            <h3 class="cfb-card-title">{{ latestFeedback.title }}</h3>
            <p v-if="latestFeedback.description" class="cfb-card-body">
              {{ latestFeedback.description }}
            </p>
            <p class="cfb-card-foot">教练已对此条作出反馈</p>
          </article>
        </section>

        <section v-if="earlierFeedbacks.length > 0" class="cfb-block" aria-labelledby="cfb-earlier-heading">
          <h2 id="cfb-earlier-heading" class="cfb-block-title">更早的反馈</h2>
          <div class="cfb-stack">
            <article
              v-for="item in earlierFeedbacks"
              :key="item.id"
              class="cfb-card cfb-card--compact"
            >
              <div class="cfb-card-head">
                <p class="cfb-compact-time">{{ formatDateTime(item.updatedAt) }}</p>
                <RiskBadge :level="item.riskLevel" />
              </div>
              <h3 class="cfb-compact-title">{{ item.title }}</h3>
            </article>
          </div>
        </section>

        <div v-if="allItems.length === 0" class="cfb-empty" role="status">
          <span class="cfb-empty-icon" aria-hidden="true">
            <Inbox :size="40" stroke-width="2" />
          </span>
          <p class="cfb-empty-title">暂无新的教练反馈</p>
          <p class="cfb-empty-desc">教练查看你的训练记录后，会在这里给出建议</p>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.cfb-page {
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

.cfb-shell {
  width: 100%;
  max-width: min(920px, 100%);
  margin: 0 auto;
  padding: clamp(14px, 2.4vw, 24px) clamp(12px, 2.6vw, 24px)
    clamp(100px, 16vh, 128px);
  box-sizing: border-box;
}

.cfb-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-bottom: clamp(12px, 2vw, 16px);
  padding: 8px 12px 8px 4px;
  border: none;
  border-radius: 999px;
  background: rgba(8, 12, 9, 0.45);
  color: rgba(220, 231, 210, 0.88);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: color 0.2s ease, background 0.2s ease;
}

.cfb-back:hover {
  color: #ecfccb;
  background: rgba(15, 24, 18, 0.65);
}

.cfb-hero {
  position: relative;
  overflow: hidden;
  border-radius: 22px;
  margin-bottom: clamp(12px, 2vw, 16px);
  padding: clamp(18px, 2.8vw, 26px) clamp(16px, 2.6vw, 24px);
  color: #f4f4f0;
  box-shadow: 0 22px 52px -22px rgba(0, 0, 0, 0.72),
    0 0 0 1px rgba(193, 242, 77, 0.16),
    0 0 40px -18px rgba(193, 242, 77, 0.1);
}

.cfb-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(145deg, #0a120c 0%, #0d1812 44%, #050805 100%);
}

.cfb-hero-spot {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(
      65% 50% at 92% 0%,
      rgba(193, 242, 77, 0.16),
      transparent 52%
    ),
    radial-gradient(55% 42% at 0% 100%, rgba(15, 118, 110, 0.18), transparent 52%);
  pointer-events: none;
}

.cfb-hero-inner {
  position: relative;
  z-index: 1;
}

.cfb-hero-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(167, 211, 167, 0.55);
  margin-bottom: 8px;
}

.cfb-hero-title {
  margin: 0 0 8px;
  font-family: var(--font-cn-display);
  font-size: clamp(26px, 5vw, 36px);
  font-weight: 900;
  letter-spacing: -0.03em;
  line-height: 1.08;
  color: var(--color-sport-lime, #c1f24d);
  text-shadow: 0 0 32px rgba(193, 242, 77, 0.28),
    0 2px 0 rgba(0, 0, 0, 0.32);
}

.cfb-hero-sub {
  margin: 0;
  max-width: 32em;
  font-family: var(--font-cn-display);
  font-size: clamp(13px, 1.35vw, 15px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(220, 231, 210, 0.86);
}

.cfb-tip {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: clamp(14px, 2.2vw, 20px);
  padding: clamp(12px, 2vw, 16px) clamp(14px, 2vw, 18px);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(22, 101, 52, 0.12);
  box-shadow: 0 16px 40px -20px rgba(0, 0, 0, 0.45);
  position: relative;
  overflow: hidden;
}

.cfb-tip::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  background: linear-gradient(180deg, #c1f24d 0%, #166534 100%);
}

.cfb-tip-icon {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(220, 252, 231, 0.95);
  color: #166534;
  box-shadow: inset 0 0 0 1px rgba(34, 197, 94, 0.18);
}

.cfb-tip-text {
  margin: 2px 0 0;
  font-size: 13px;
  line-height: 1.55;
  font-weight: 600;
  color: rgba(51, 65, 85, 0.82);
}

.cfb-skeleton-card {
  border-radius: 22px;
  padding: clamp(18px, 2.4vw, 24px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 48px -24px rgba(0, 0, 0, 0.5);
}

.cfb-block {
  margin-bottom: clamp(14px, 2.2vw, 20px);
}

.cfb-block-title {
  margin: 0 0 10px 2px;
  font-family: var(--font-cn-display);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(193, 242, 77, 0.55);
}

.cfb-card {
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.52),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  padding: clamp(16px, 2.2vw, 22px);
  box-sizing: border-box;
}

.cfb-card--featured {
  position: relative;
  overflow: hidden;
}

.cfb-card--featured::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  border-radius: 3px 0 0 3px;
  background: linear-gradient(180deg, #c1f24d 0%, #166534 100%);
}

.cfb-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid rgba(22, 101, 52, 0.1);
}

.cfb-card-k {
  display: block;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.45);
  margin-bottom: 4px;
}

.cfb-card-time {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(17px, 2.6vw, 21px);
  font-weight: 800;
  letter-spacing: -0.02em;
  color: #14532d;
}

.cfb-card-title {
  margin: 0 0 10px;
  font-family: var(--font-cn-display);
  font-size: clamp(17px, 2.4vw, 20px);
  font-weight: 900;
  letter-spacing: -0.02em;
  line-height: 1.35;
  color: #0f172a;
}

.cfb-card-body {
  margin: 0;
  font-size: 14px;
  line-height: 1.65;
  font-weight: 500;
  color: rgba(51, 65, 85, 0.78);
}

.cfb-card-foot {
  margin: 14px 0 0;
  padding-top: 12px;
  border-top: 1px dashed rgba(22, 101, 52, 0.15);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.45);
}

.cfb-stack {
  display: flex;
  flex-direction: column;
  gap: clamp(12px, 2vw, 16px);
}

.cfb-card--compact {
  padding: clamp(14px, 2vw, 18px);
}

.cfb-compact-time {
  margin: 0;
  font-size: 13px;
  font-weight: 700;
  color: rgba(22, 101, 52, 0.75);
}

.cfb-compact-title {
  margin: 8px 0 0;
  font-family: var(--font-cn-display);
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.015em;
  line-height: 1.35;
  color: #0f172a;
}

.cfb-empty {
  border-radius: 22px;
  padding: clamp(32px, 6vw, 48px) clamp(18px, 3vw, 28px);
  text-align: center;
  background: rgba(255, 255, 255, 0.96);
  border: 1px dashed rgba(22, 101, 52, 0.22);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.48);
}

.cfb-empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  margin-bottom: 14px;
  border-radius: 999px;
  background: rgba(220, 252, 231, 0.95);
  color: rgba(22, 101, 52, 0.55);
  box-shadow: inset 0 0 0 1px rgba(34, 197, 94, 0.15);
}

.cfb-empty-title {
  margin: 0 0 8px;
  font-family: var(--font-cn-display);
  font-size: 17px;
  font-weight: 900;
  color: #14532d;
}

.cfb-empty-desc {
  margin: 0;
  font-size: 14px;
  line-height: 1.55;
  color: rgba(51, 65, 85, 0.72);
}
</style>
