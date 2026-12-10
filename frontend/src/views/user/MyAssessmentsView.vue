<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import StageTag from '@/components/common/StageTag.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { getAssessments } from '@/api/assessments'
import { useAuthStore } from '@/stores/auth'
import { storeToRefs } from 'pinia'
import { getOptionalUserId } from '@/utils/authUser'
import type { Assessment } from '@/api/types'
import { ClipboardList, RefreshCcw, ChevronLeft } from 'lucide-vue-next'

const router = useRouter()
const authStore = useAuthStore()
const { user } = storeToRefs(authStore)

const loading = ref(true)
const assessments = ref<Assessment[]>([])

const latestAssessment = computed<Assessment | null>(() => assessments.value[0] || null)
const historyAssessments = computed<Assessment[]>(() => assessments.value.slice(1))

const stageDescriptions: Record<string, string> = {
  protect: '保护期：以休息和消肿为主',
  recover: '恢复期：恢复关节活动度和基础力量',
  strengthen: '强化期：提升本体感觉和运动能力',
  return: '重返期：专项训练，准备重返运动'
}

function parseRiskLevel(summary: string, riskFlag: boolean): Assessment['riskLevel'] {
  const m = summary.match(/风险等级：\s*(high|medium|low)/i)
  if (m) return m[1].toLowerCase() as Assessment['riskLevel']
  if (riskFlag) return 'medium'
  return 'low'
}

function parseSuggestedStage(summary: string): Assessment['suggestedStage'] {
  const m = summary.match(/推荐阶段：\s*(protect|recover|strengthen|return)/i)
  if (m) return m[1].toLowerCase() as Assessment['suggestedStage']
  if (summary.includes('保护')) return 'protect'
  if (summary.includes('恢复')) return 'recover'
  if (summary.includes('强化') || summary.includes('力量')) return 'strengthen'
  if (summary.includes('重返') || summary.includes('回归') || summary.includes('返场')) return 'return'
  return 'recover'
}

function parseTargetSport(summary: string): string {
  const m = summary.match(/目标运动：([^；]*)/)
  if (m) {
    const v = m[1].trim()
    if (v && v !== '—') return v
  }
  return '未填写'
}

function mapBackendAssessment(row: any): Assessment {
  const summary = String(row.result_summary ?? '')
  const riskLevel = parseRiskLevel(summary, Boolean(row.risk_flag))
  const suggestedStage = parseSuggestedStage(summary)
  const targetSport = parseTargetSport(summary)
  const createdAt =
    typeof row.created_at === 'string' ? row.created_at : String(row.created_at ?? '')

  return {
    id: row.id,
    userId: Number(row.user_id ?? 0),
    injuryDate: '',
    injuryCause: '',
    painScore: row.score ?? 0,
    hasSwelling: false,
    walkPain: false,
    canJog: false,
    canSingleStand: false,
    canSingleHeel: false,
    canJump: false,
    hasInstability: false,
    hasSeenDoctor: false,
    doctorRestricted: false,
    targetSport,
    mainConcern: '',
    suggestedStage,
    riskLevel,
    createdAt
  }
}

onMounted(async () => {
  try {
    const userId = getOptionalUserId(user.value)
    if (!userId) {
      assessments.value = []
      return
    }
    const rows = await getAssessments({ user_id: userId })
    const list = Array.isArray(rows) ? rows : []
    const mapped = list.map(mapBackendAssessment)
    mapped.sort(
      (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
    )
    assessments.value = mapped
  } catch (e) {
    console.error('[MyAssessmentsView] getAssessments failed', e)
    assessments.value = []
  } finally {
    loading.value = false
  }
})

function formatDate(dateStr: string): string {
  const d = new Date(dateStr)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function goNewAssessment() {
  router.push('/assessment')
}

function goBack() {
  router.push('/profile')
}
</script>

<template>
  <div class="mas-page">
    <div class="mas-shell">
      <button type="button" class="mas-back" @click="goBack">
        <ChevronLeft :size="18" stroke-width="2.2" aria-hidden="true" />
        返回我的
      </button>

      <header class="mas-hero" aria-labelledby="mas-hero-title">
        <div class="mas-hero-bg" aria-hidden="true" />
        <div class="mas-hero-spot" aria-hidden="true" />
        <div class="mas-hero-inner">
          <span class="mas-hero-en">SELF-TEST · 自测与阶段</span>
          <h1 id="mas-hero-title" class="mas-hero-title">我的自测表</h1>
          <p class="mas-hero-sub">
            查看每一次自测结果，了解恢复状态变化
          </p>
        </div>
      </header>

      <div v-if="loading" class="mas-skeleton-card">
        <LoadingSkeleton type="card" />
      </div>

      <template v-else>
        <section class="mas-block" aria-labelledby="mas-latest-heading">
          <h2 id="mas-latest-heading" class="mas-block-title">最近一次自测</h2>

          <div v-if="latestAssessment" class="mas-card mas-card--featured">
            <div class="mas-card-top">
              <div class="mas-card-top-copy">
                <span class="mas-card-k">提交时间</span>
                <p class="mas-card-date">{{ formatDate(latestAssessment.createdAt) }}</p>
              </div>
            </div>

            <ul class="mas-kv" aria-label="自测概要">
              <li class="mas-kv-row">
                <span class="mas-kv-k">建议阶段</span>
                <span class="mas-kv-v">
                  <StageTag :stage="latestAssessment.suggestedStage" />
                </span>
              </li>
              <li class="mas-kv-row">
                <span class="mas-kv-k">风险等级</span>
                <span class="mas-kv-v">
                  <RiskBadge :level="latestAssessment.riskLevel" />
                </span>
              </li>
              <li class="mas-kv-row">
                <span class="mas-kv-k">疼痛评分</span>
                <span class="mas-kv-v mas-kv-num">{{ latestAssessment.painScore }} / 10</span>
              </li>
              <li class="mas-kv-row">
                <span class="mas-kv-k">目标运动</span>
                <span class="mas-kv-v">{{ latestAssessment.targetSport || '—' }}</span>
              </li>
            </ul>

            <p class="mas-stage-desc">
              {{ stageDescriptions[latestAssessment.suggestedStage] }}
            </p>
          </div>

          <div v-else class="mas-empty-panel">
            <EmptyState
              title="暂无自测记录"
              description="完成首次自测后，结果会展示在这里"
              button-text="去做自测"
              @action="goNewAssessment"
            />
          </div>
        </section>

        <section class="mas-block" aria-labelledby="mas-history-heading">
          <h2 id="mas-history-heading" class="mas-block-title">历史记录</h2>

          <div v-if="historyAssessments.length > 0" class="mas-history">
            <article
              v-for="item in historyAssessments"
              :key="item.id"
              class="mas-record"
            >
              <div class="mas-record-head">
                <time class="mas-record-date" :datetime="item.createdAt">{{ formatDate(item.createdAt) }}</time>
                <StageTag :stage="item.suggestedStage" />
              </div>
              <div class="mas-record-foot">
                <span class="mas-record-pain">疼痛 {{ item.painScore }} / 10</span>
                <RiskBadge :level="item.riskLevel" />
              </div>
            </article>
          </div>

          <div v-else class="mas-history-empty" role="status">
            <span class="mas-history-empty-icon" aria-hidden="true">
              <ClipboardList :size="28" stroke-width="2" />
            </span>
            <p class="mas-history-empty-text">暂无更早的历史记录</p>
          </div>
        </section>

        <button
          v-if="latestAssessment"
          type="button"
          class="mas-cta"
          @click="goNewAssessment"
        >
          <RefreshCcw :size="18" stroke-width="2.2" aria-hidden="true" />
          重新自测
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.mas-page {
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

.mas-shell {
  width: 100%;
  max-width: min(920px, 100%);
  margin: 0 auto;
  padding: clamp(14px, 2.4vw, 24px) clamp(12px, 2.6vw, 24px)
    clamp(100px, 16vh, 128px);
  box-sizing: border-box;
}

.mas-back {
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

.mas-back:hover {
  color: #ecfccb;
  background: rgba(15, 24, 18, 0.65);
}

/* —— 顶部品牌区（紧凑） —— */
.mas-hero {
  position: relative;
  overflow: hidden;
  border-radius: 22px;
  margin-bottom: clamp(14px, 2.2vw, 20px);
  padding: clamp(18px, 2.8vw, 26px) clamp(16px, 2.6vw, 24px);
  color: #f4f4f0;
  box-shadow: 0 22px 52px -22px rgba(0, 0, 0, 0.72),
    0 0 0 1px rgba(193, 242, 77, 0.16),
    0 0 40px -18px rgba(193, 242, 77, 0.1);
}

.mas-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(145deg, #0a120c 0%, #0d1812 44%, #050805 100%);
}

.mas-hero-spot {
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

.mas-hero-inner {
  position: relative;
  z-index: 1;
}

.mas-hero-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(167, 211, 167, 0.55);
  margin-bottom: 8px;
}

.mas-hero-title {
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

.mas-hero-sub {
  margin: 0;
  max-width: 32em;
  font-family: var(--font-cn-display);
  font-size: clamp(13px, 1.35vw, 15px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(220, 231, 210, 0.86);
}

.mas-skeleton-card {
  border-radius: 22px;
  padding: clamp(18px, 2.4vw, 24px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 48px -24px rgba(0, 0, 0, 0.5);
}

.mas-block {
  margin-bottom: clamp(14px, 2.2vw, 20px);
}

.mas-block-title {
  margin: 0 0 10px 2px;
  font-family: var(--font-cn-display);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(193, 242, 77, 0.55);
}

.mas-card {
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.52),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  padding: clamp(16px, 2.2vw, 22px);
  box-sizing: border-box;
}

.mas-card--featured {
  position: relative;
  overflow: hidden;
}

.mas-card--featured::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  border-radius: 3px 0 0 3px;
  background: linear-gradient(180deg, #c1f24d 0%, #166534 100%);
}

.mas-card-top {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  margin-bottom: 4px;
  border-bottom: 1px solid rgba(22, 101, 52, 0.1);
}

.mas-card-k {
  display: block;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.45);
  margin-bottom: 4px;
}

.mas-card-date {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(22px, 3.6vw, 28px);
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #14532d;
}

.mas-kv {
  height: auto;
  min-height: 28px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 800;
}

.mas-kv {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0;
}

.mas-kv-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid rgba(22, 101, 52, 0.07);
}

.mas-kv-row:last-of-type {
  border-bottom: none;
}

.mas-kv-k {
  font-size: 13px;
  font-weight: 600;
  color: rgba(51, 65, 85, 0.65);
  flex-shrink: 0;
}

.mas-kv-v {
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
  text-align: right;
  min-width: 0;
}

.mas-kv-num {
  font-family: var(--font-cn-display);
  font-size: 18px;
  font-weight: 900;
  color: #166534;
}

.mas-stage-desc {
  margin: 14px 0 0;
  padding-top: 14px;
  border-top: 1px dashed rgba(22, 101, 52, 0.15);
  font-size: 13px;
  line-height: 1.65;
  color: rgba(51, 65, 85, 0.78);
}

.mas-empty-panel {
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.52);
  overflow: hidden;
}

.mas-history {
  display: flex;
  flex-direction: column;
  gap: clamp(12px, 2vw, 16px);
}

.mas-record {
  border-radius: 22px;
  padding: clamp(14px, 2vw, 18px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 18px 44px -22px rgba(0, 0, 0, 0.48),
    0 0 0 1px rgba(20, 20, 20, 0.04);
}

.mas-record-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.mas-record-date {
  font-family: var(--font-cn-display);
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: #14532d;
}

.mas-record-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.mas-record-pain {
  font-size: 13px;
  font-weight: 600;
  color: rgba(51, 65, 85, 0.72);
}

.mas-history-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: clamp(20px, 3vw, 28px);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.94);
  border: 1px dashed rgba(22, 101, 52, 0.22);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.06);
}

.mas-history-empty-icon {
  display: flex;
  color: rgba(22, 101, 52, 0.45);
}

.mas-history-empty-text {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: rgba(51, 65, 85, 0.65);
}

.mas-cta {
  width: 100%;
  margin-top: clamp(6px, 1.2vw, 12px);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 14px 18px;
  border-radius: 18px;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 800;
  cursor: pointer;
  border: 1px solid rgba(22, 101, 52, 0.2);
  background: linear-gradient(180deg, #ecfccb 0%, #d9f99d 100%);
  color: #14532d;
  box-shadow: 0 16px 36px -18px rgba(0, 0, 0, 0.45);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.mas-cta:hover {
  transform: translateY(-1px);
  box-shadow: 0 20px 40px -16px rgba(22, 101, 52, 0.35);
}

@media (prefers-reduced-motion: reduce) {
  .mas-cta:hover {
    transform: none;
  }
}
</style>
