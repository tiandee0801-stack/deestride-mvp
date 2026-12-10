<script setup lang="ts">
import { ref, onMounted, onActivated, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { Plus } from 'lucide-vue-next'
import LogCard from '@/components/cards/LogCard.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { getTrainingLogs, normalizeTrainingLogList } from '@/api/trainingLogs'
import { useAuthStore } from '@/stores/auth'
import { readApiError } from '@/api/users'
import { getOptionalUserId } from '@/utils/authUser'
import {
  parseInstabilityStatusFromRow,
  parseSwellingChangeFromRow,
  type TrainingLog
} from '@/api/types'

type LogListItem = TrainingLog & { cardTitle?: string }

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const { user } = storeToRefs(authStore)

const loading = ref(true)
const logs = ref<LogListItem[]>([])
const listError = ref('')
const missingUserError = ref(false)

function mapStageFromTitle(title?: string): TrainingLog['stage'] {
  const t = title ?? ''
  if (!t) return 'recover'
  if (t.includes('保护')) return 'protect'
  if (t.includes('恢复')) return 'recover'
  if (t.includes('强化') || t.includes('力量')) return 'strengthen'
  if (t.includes('重返') || t.includes('回归') || t.includes('返场')) return 'return'
  return 'recover'
}

function parseCompletionStatusFromRow(
  row: Record<string, unknown>
): TrainingLog['completionStatus'] {
  const value = String(row.completion_status ?? row.completionStatus ?? 'completed')
  if (value === 'completed' || value === 'partial' || value === 'incomplete') {
    return value
  }
  return 'completed'
}

function resolveLogStage(
  row: Record<string, unknown>,
  title: string
): TrainingLog['stage'] {
  const raw = row.stage
  if (
    raw === 'protect' ||
    raw === 'recover' ||
    raw === 'strengthen' ||
    raw === 'return'
  ) {
    return raw
  }
  return mapStageFromTitle(title)
}

function mapRiskFromPain(score: number): TrainingLog['riskLevel'] {
  if (score >= 7) return 'high'
  if (score >= 4) return 'medium'
  return 'low'
}

function mapBackendTrainingLog(row: Record<string, unknown>): LogListItem {
  const rawPain = row.pain_after ?? row.pain_before ?? 0
  const painScore = Number(rawPain) || 0
  const titleStr = String(row.title ?? '')
  const createdAt =
    typeof row.created_at === 'string'
      ? row.created_at
      : String(row.created_at ?? '')
  const logDate = createdAt.slice(0, 10) || '1970-01-01'

  return {
    id: Number(row.id ?? 0),
    userId: Number(row.user_id ?? 0),
    logDate,
    createdAt,
    stage: resolveLogStage(row, titleStr),
    content: String(row.content ?? ''),
    completionStatus: parseCompletionStatusFromRow(row),
    painScore,
    swellingChange: parseSwellingChangeFromRow(row),
    instabilityStatus: parseInstabilityStatusFromRow(row),
    fatigueLever: 1,
    note: '',
    needCoachReview: false,
    riskLevel: mapRiskFromPain(painScore),
    videoId: undefined,
    cardTitle: titleStr.trim() || undefined
  }
}

const totalLogs = computed(() => logs.value.length)

const latestLogDate = computed(() => {
  if (!logs.value.length) return '—'
  const sorted = [...logs.value].sort(
    (a, b) => new Date(b.logDate).getTime() - new Date(a.logDate).getTime()
  )
  return sorted[0].logDate
})

async function loadLogs() {
  loading.value = true
  listError.value = ''
  missingUserError.value = false
  try {
    const userId = getOptionalUserId(user.value)
    if (!userId) {
      logs.value = []
      missingUserError.value = true
      listError.value = '无法识别当前学员，请重新登录后再查看训练日志'
      return
    }
    const raw = await getTrainingLogs({ user_id: userId })
    const list = normalizeTrainingLogList(raw)
    const mapped = list.map((row) => mapBackendTrainingLog(row))
    mapped.sort(
      (a, b) =>
        new Date(b.createdAt || b.logDate).getTime() -
        new Date(a.createdAt || a.logDate).getTime()
    )
    logs.value = mapped
  } catch (e) {
    console.error('[LogsListView] getTrainingLogs failed', e)
    logs.value = []
    listError.value = readApiError(e, '训练日志加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

onMounted(loadLogs)
onActivated(loadLogs)
watch(
  () => route.query.refresh,
  (value) => {
    if (value != null && route.name === 'logs') {
      loadLogs()
    }
  }
)

function goToDetail(id: number) {
  router.push(`/logs/${id}`)
}

function goToNew() {
  router.push('/logs/new')
}
</script>

<template>
  <div class="logs-page">
    <div class="logl-shell">
      <section class="logl-hero" aria-labelledby="logl-hero-title">
        <div class="logl-hero-bg" aria-hidden="true" />
        <div class="logl-hero-spot" aria-hidden="true" />

        <div class="logl-hero-inner">
          <div class="logl-hero-copy">
            <span class="logl-hero-en">TRAINING LOG · 复训记录</span>
            <h1 id="logl-hero-title" class="logl-hero-title">训练日志</h1>
            <p class="logl-hero-sub">
              记录每一次训练，看到恢复的连续变化
            </p>
          </div>
        </div>
      </section>

      <section class="logl-stats" aria-label="训练日志概览">
        <article class="logl-stat-card">
          <span class="logl-stat-k">总训练记录</span>
          <p class="logl-stat-inline">
            <span class="logl-stat-num">{{ totalLogs }}</span>
            <span class="logl-stat-unit">条</span>
          </p>
        </article>
        <article class="logl-stat-card">
          <span class="logl-stat-k">最近一次</span>
          <span class="logl-stat-date">{{ latestLogDate }}</span>
        </article>
      </section>

      <div v-if="loading" class="logl-skeleton-card">
        <LoadingSkeleton type="list" :lines="4" />
      </div>

      <template v-else>
        <div v-if="listError" class="logl-error-card" role="alert">
          {{ listError }}
        </div>

        <div v-if="logs.length > 0" class="logs-list">
          <div
            v-for="log in logs"
            :key="log.id"
            class="logl-item"
          >
            <LogCard
              :id="log.id"
              :date="log.logDate"
              :stage="log.stage"
              :title="log.cardTitle"
              :content="log.content"
              :completion="log.completionStatus"
              :pain-score="log.painScore"
              @click="goToDetail"
            />
          </div>
        </div>

        <section v-else class="logl-empty-card" aria-live="polite">
          <div class="logl-empty-ribbon" aria-hidden="true" />
          <h2 class="logl-empty-title">
            {{ missingUserError ? '请先登录' : '暂无训练日志' }}
          </h2>
          <p class="logl-empty-desc">
            {{
              missingUserError
                ? '登录后即可查看并记录你的训练日志'
                : '完成训练后，可以在这里回看你的恢复过程'
            }}
          </p>
          <button type="button" class="logl-btn logl-btn--primary" @click="goToNew">
            新建日志
          </button>
        </section>
      </template>

      <button
        type="button"
        class="logl-fab"
        aria-label="新建训练日志"
        @click="goToNew"
      >
        <Plus :size="22" stroke-width="2.5" aria-hidden="true" />
        <span class="logl-fab-text">新建</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.logs-page {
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

.logl-shell {
  width: 100%;
  max-width: min(920px, 100%);
  margin: 0 auto;
  padding: clamp(16px, 2.4vw, 28px) clamp(14px, 2.8vw, 28px)
    clamp(120px, 18vh, 140px);
  box-sizing: border-box;
}

.logl-hero {
  position: relative;
  overflow: hidden;
  border-radius: 26px;
  margin-bottom: clamp(16px, 2.4vw, 22px);
  padding: clamp(22px, 3.6vw, 36px) clamp(18px, 3vw, 32px);
  color: var(--color-white-cloud, #f4f4f0);
  box-shadow: 0 28px 60px -24px rgba(0, 0, 0, 0.75),
    0 0 0 1px rgba(193, 242, 77, 0.18),
    0 0 48px -20px rgba(193, 242, 77, 0.12);
}

.logl-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(155deg, #0a0f0a 0%, #0f1611 38%, #050805 100%);
}

.logl-hero-spot {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(
      75% 60% at 92% 8%,
      rgba(193, 242, 77, 0.16),
      transparent 55%
    ),
    radial-gradient(
      60% 45% at 8% 100%,
      rgba(15, 118, 110, 0.18),
      transparent 55%
    );
  pointer-events: none;
}

.logl-hero::after {
  content: 'TRAINING';
  position: absolute;
  right: -2%;
  bottom: -10%;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: clamp(48px, 12vw, 88px);
  font-weight: 900;
  letter-spacing: -0.04em;
  line-height: 1;
  color: transparent;
  -webkit-text-stroke: 1px rgba(255, 255, 255, 0.05);
  pointer-events: none;
  user-select: none;
  z-index: 0;
}

.logl-hero-inner {
  position: relative;
  z-index: 1;
}

.logl-hero-copy {
  max-width: 100%;
}

.logl-hero-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(167, 211, 167, 0.55);
  margin-bottom: 10px;
}

.logl-hero-title {
  margin: 0 0 12px;
  font-family: var(--font-cn-display);
  font-size: clamp(34px, 6.2vw, 52px);
  font-weight: 900;
  letter-spacing: -0.035em;
  line-height: 1.02;
  color: var(--color-sport-lime, #c1f24d);
  text-shadow: 0 0 42px rgba(193, 242, 77, 0.35),
    0 2px 0 rgba(0, 0, 0, 0.35);
}

.logl-hero-sub {
  margin: 0;
  max-width: 28em;
  font-family: var(--font-cn-display);
  font-size: clamp(14px, 1.45vw, 17px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(220, 231, 210, 0.88);
}

/* —— 概览：两张均分 —— */
.logl-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: clamp(10px, 2vw, 16px);
  margin-bottom: clamp(14px, 2.2vw, 20px);
}

.logl-stat-card {
  border-radius: 22px;
  padding: clamp(14px, 2vw, 18px) clamp(12px, 1.8vw, 16px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 48px -24px rgba(0, 0, 0, 0.5),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.logl-stat-k {
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.45);
}

.logl-stat-inline {
  display: flex;
  flex-wrap: nowrap;
  align-items: baseline;
  gap: 6px;
  margin: 0;
  line-height: 1;
}

.logl-stat-num {
  font-family: var(--font-cn-display);
  font-size: clamp(32px, 5vw, 44px);
  font-weight: 900;
  letter-spacing: -0.03em;
  color: #14532d;
}

.logl-stat-unit {
  font-family: var(--font-cn-display);
  font-size: clamp(14px, 1.9vw, 17px);
  font-weight: 700;
  color: rgba(22, 101, 52, 0.62);
  white-space: nowrap;
}

.logl-stat-date {
  font-family: var(--font-cn-display);
  font-size: clamp(17px, 2.4vw, 21px);
  font-weight: 800;
  letter-spacing: -0.02em;
  color: #14532d;
  word-break: break-all;
}

.logl-skeleton-card {
  border-radius: 22px;
  padding: clamp(18px, 2.4vw, 24px);
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 48px -24px rgba(0, 0, 0, 0.48);
}

.logl-error-card {
  margin-bottom: clamp(14px, 2.2vw, 20px);
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(254, 226, 226, 0.92);
  border: 1px solid rgba(248, 113, 113, 0.35);
  color: #991b1b;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
}

.logs-list {
  display: flex;
  flex-direction: column;
  gap: clamp(14px, 2vw, 18px);
}

.logl-item :deep(.log-card) {
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 24px 56px -22px rgba(0, 0, 0, 0.55),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  padding: clamp(18px, 2.4vw, 22px);
  transition: transform 0.22s ease, box-shadow 0.22s ease;
}

.logl-item :deep(.log-card:hover) {
  transform: translateY(-3px);
  box-shadow: 0 28px 64px -22px rgba(0, 0, 0, 0.58),
    0 0 0 1px rgba(193, 242, 77, 0.22);
}

.logl-item :deep(.log-header) {
  align-items: center;
}

.logl-item :deep(.log-date) {
  font-size: clamp(18px, 2.4vw, 22px);
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #14532d;
}

.logl-item :deep(.stage-tag) {
  font-size: 13px;
  font-weight: 700;
  height: auto;
  min-height: 30px;
  padding: 7px 16px;
  border-radius: 9999px;
}

.logl-item :deep(.stage-strengthen) {
  background: rgba(220, 252, 231, 0.95);
  color: #15803d;
  border: 1px solid rgba(34, 197, 94, 0.25);
}

.logl-item :deep(.log-content) {
  color: rgba(21, 64, 42, 0.78);
}

.logl-item :deep(.log-footer) {
  align-items: center;
}

.logl-item :deep(.log-pain) {
  gap: 10px;
  align-items: center;
}

.logl-item :deep(.pain-label) {
  font-size: 13px;
  font-weight: 700;
  color: rgba(22, 101, 52, 0.58);
}

.logl-item :deep(.pain-score-badge.circle) {
  width: 36px;
  height: 36px;
  font-size: 15px;
}

.logl-item :deep(.status-completed) {
  background: rgba(220, 252, 231, 0.95);
  color: #15803d;
  border: 1px solid rgba(34, 197, 94, 0.25);
}

.logl-item :deep(.status-partial) {
  background: rgba(254, 249, 195, 0.9);
  color: #a16207;
  border: 1px solid rgba(234, 179, 8, 0.35);
}

.logl-item :deep(.status-incomplete) {
  background: rgba(254, 226, 226, 0.85);
  color: #b91c1c;
  border: 1px solid rgba(248, 113, 113, 0.35);
}

.logl-item :deep(.score-low) {
  background: rgba(204, 251, 241, 0.9);
  color: #0f7669;
  border: 1px solid rgba(45, 212, 191, 0.35);
}

.logl-item :deep(.score-medium) {
  background: rgba(254, 249, 195, 0.95);
  color: #a16207;
}

.logl-item :deep(.score-high) {
  background: rgba(254, 226, 226, 0.95);
  color: #b91c1c;
}

.logl-empty-card {
  position: relative;
  overflow: hidden;
  text-align: center;
  border-radius: 26px;
  padding: clamp(36px, 6vw, 52px) clamp(20px, 4vw, 32px);
  background: rgba(255, 255, 255, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 24px 56px -26px rgba(0, 0, 0, 0.55);
}

.logl-empty-ribbon {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 5px;
  background: linear-gradient(
    90deg,
    var(--color-sport-teal, #0f7669),
    var(--color-sport-lime),
    var(--color-sport-teal, #0f7669)
  );
}

.logl-empty-title {
  position: relative;
  margin: 12px 0 12px;
  font-family: var(--font-cn-display);
  font-size: clamp(20px, 3vw, 24px);
  font-weight: 900;
  color: #166534;
  letter-spacing: -0.02em;
}

.logl-empty-desc {
  position: relative;
  margin: 0 auto 24px;
  max-width: 26em;
  font-family: var(--font-cn-display);
  font-size: 15px;
  line-height: 1.65;
  font-weight: 500;
  color: rgba(21, 64, 42, 0.78);
}

.logl-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 48px;
  padding: 0 28px;
  border-radius: 999px;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 800;
  border: none;
  cursor: pointer;
  transition: transform 0.22s ease, box-shadow 0.22s ease;
}

.logl-btn--primary {
  color: #0a0a0a;
  background: linear-gradient(
    135deg,
    var(--color-sport-lime) 0%,
    #bef264 45%,
    #86efac 100%
  );
  box-shadow: 0 12px 28px -10px rgba(22, 101, 52, 0.45),
    0 0 0 1px rgba(255, 255, 255, 0.35) inset;
}

.logl-btn--primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 18px 36px -12px rgba(22, 101, 52, 0.5);
}

.logl-fab {
  position: fixed;
  z-index: 40;
  right: clamp(16px, 4vw, 28px);
  bottom: clamp(92px, 14vh, 120px);
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 52px;
  padding: 0 20px 0 18px;
  border-radius: 999px;
  border: none;
  cursor: pointer;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 800;
  color: #0a0a0a;
  background: linear-gradient(
    135deg,
    var(--color-sport-lime) 0%,
    #bef264 50%,
    #86efac 100%
  );
  box-shadow: 0 16px 40px -12px rgba(0, 0, 0, 0.65),
    0 0 0 1px rgba(255, 255, 255, 0.35) inset,
    0 0 32px -8px rgba(193, 242, 77, 0.45);
  transition: transform 0.22s ease, box-shadow 0.22s ease;
}

.logl-fab:hover {
  transform: translateY(-3px);
  box-shadow: 0 22px 48px -14px rgba(0, 0, 0, 0.7),
    0 0 0 1px rgba(255, 255, 255, 0.45) inset,
    0 0 40px -6px rgba(193, 242, 77, 0.55);
}

.logl-fab-text {
  padding-right: 4px;
}

@media (max-width: 768px) {
  .logl-hero {
    border-radius: 22px;
    padding: clamp(18px, 4vw, 24px) clamp(14px, 3.5vw, 18px);
  }

  .logl-stats {
    grid-template-columns: 1fr;
  }

  .logl-fab-text {
    display: none;
  }

  .logl-fab {
    width: 56px;
    height: 56px;
    min-height: 56px;
    padding: 0;
    justify-content: center;
    border-radius: 50%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .logl-item :deep(.log-card),
  .logl-item :deep(.log-card:hover),
  .logl-fab,
  .logl-fab:hover,
  .logl-btn--primary,
  .logl-btn--primary:hover {
    transition: none !important;
    transform: none !important;
  }
}
</style>
