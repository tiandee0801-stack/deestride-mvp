<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import StatCard from '@/components/cards/StatCard.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import StageTag from '@/components/common/StageTag.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { getAdminStats, getRiskTickets, getAdminTrainingLogs, getAdminUsers } from '@/api/admin'
import { getAssessments } from '@/api/assessments'
import { resolveLearnerDisplayName } from '@/utils/authUser'
import { countPendingTickets, isPendingTicketRow, mapTicketUiStatus } from '@/utils/ticketStatus'

const router = useRouter()
const loading = ref(true)

type StageValue = 'protect' | 'recover' | 'strengthen' | 'return'
type RiskLevel = 'high' | 'medium' | 'low'

const dashboardData = ref({
  pendingTickets: 0,
  highRiskTickets: 0,
  todayCheckins: 0,
  totalUsers: 0,
  recentTickets: [] as any[],
  recentLogs: [] as any[],
  recentAssessments: [] as any[]
})

function mapRiskLevel(value?: string): RiskLevel {
  if (value === 'high') return 'high'
  if (value === 'medium') return 'medium'
  if (value === 'low' || value === 'normal') return 'low'
  return 'low'
}

function mapCurrentStage(value?: string): StageValue {
  if (!value) return 'recover'
  if (
    value === 'protect' ||
    value === 'recover' ||
    value === 'strengthen' ||
    value === 'return'
  ) {
    return value
  }
  if (value.includes('保护')) return 'protect'
  if (value.includes('基础') || value.includes('恢复')) return 'recover'
  if (value.includes('强化') || value.includes('力量')) return 'strengthen'
  if (value.includes('重返') || value.includes('回归') || value.includes('返场')) {
    return 'return'
  }
  return 'recover'
}

function parseRiskFromSummary(summary: string): RiskLevel | null {
  if (!summary) return null
  const m = summary.match(/风险等级[：:]\s*(high|medium|low|normal)/i)
  if (m) {
    const v = m[1].toLowerCase()
    return v === 'normal' ? 'low' : (v as RiskLevel)
  }
  if (/高风险/.test(summary)) return 'high'
  if (/中风险/.test(summary)) return 'medium'
  if (/低风险/.test(summary)) return 'low'
  return null
}

function sortByCreatedAtDesc<T extends { created_at?: string }>(rows: T[]): T[] {
  return [...rows].sort(
    (a, b) =>
      new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime()
  )
}

function buildLearnerNameMap(rows: unknown[]): Map<number, Record<string, unknown>> {
  const map = new Map<number, Record<string, unknown>>()
  for (const row of rows) {
    const item = row as Record<string, unknown>
    const userId = Number(item.id ?? item.user_id ?? 0)
    if (userId > 0) {
      map.set(userId, item)
    }
  }
  return map
}

function resolveRowLearnerName(
  row: Record<string, unknown>,
  userId: number,
  learnerNameMap: Map<number, Record<string, unknown>>
): string {
  const direct = resolveLearnerDisplayName(row, userId)
  if (!direct.startsWith('学员 #')) {
    return direct
  }
  const userRow = learnerNameMap.get(userId)
  if (userRow) {
    return resolveLearnerDisplayName(
      {
        display_user_name: userRow.display_user_name ?? userRow.displayUserName,
        user_nickname: userRow.nickname ?? userRow.user_nickname,
        user_phone: userRow.phone ?? userRow.user_phone,
        user_id: userId
      },
      userId
    )
  }
  return direct
}

function mapAdminStatsToDashboard(stats: Record<string, unknown>) {
  const risk = (stats.risk_tickets ?? {}) as Record<string, unknown>
  const users = (stats.users ?? {}) as Record<string, unknown>
  const checkins = (stats.checkins ?? {}) as Record<string, unknown>

  return {
    highRiskTickets: Number(risk.high ?? 0),
    todayCheckins: Number(checkins.total ?? 0),
    totalUsers: Number(users.total ?? 0)
  }
}

function mapPendingTicketRow(row: Record<string, unknown>) {
  const userId = Number(row.user_id ?? 0)
  return {
    id: Number(row.id ?? 0),
    title: String(row.title ?? ''),
    userName: resolveLearnerDisplayName(row, userId),
    createdAt: String(row.created_at ?? ''),
    riskLevel: mapRiskLevel(String(row.risk_level ?? '')),
    status: mapTicketUiStatus(String(row.status ?? ''))
  }
}

async function loadPendingTicketSection() {
  try {
    const raw = await getRiskTickets()
    const list = Array.isArray(raw) ? raw : []
    const pendingRows = sortByCreatedAtDesc(
      list.filter((row) =>
        isPendingTicketRow(String((row as Record<string, unknown>).status ?? ''))
      ) as { created_at?: string }[]
    )
    const pendingTickets = pendingRows.map((row) =>
      mapPendingTicketRow(row as Record<string, unknown>)
    )
    return {
      pendingTickets: countPendingTickets(pendingTickets),
      recentTickets: pendingTickets.slice(0, 5)
    }
  } catch (e) {
    console.error('[CoachDashboardView] getRiskTickets failed', e)
    return {
      pendingTickets: 0,
      recentTickets: []
    }
  }
}

async function loadRecentLogs(learnerNameMap: Map<number, Record<string, unknown>>) {
  try {
    const raw = await getAdminTrainingLogs()
    const list = Array.isArray(raw) ? raw : []
    return sortByCreatedAtDesc(list as { created_at?: string }[])
      .slice(0, 5)
      .map((row) => {
        const r = row as Record<string, unknown>
        const userId = Number(r.user_id ?? 0)
        const title = String(r.title ?? '')
        const createdAt = typeof r.created_at === 'string' ? r.created_at : ''
        return {
          id: Number(r.id ?? 0),
          userId,
          userName: resolveRowLearnerName(r, userId, learnerNameMap),
          logDate: createdAt ? createdAt.slice(0, 10) : '',
          painScore:
            r.pain_after != null
              ? Number(r.pain_after)
              : r.pain_before != null
                ? Number(r.pain_before)
                : 0,
          stage: mapCurrentStage(title)
        }
      })
  } catch (e) {
    console.error('[CoachDashboardView] getAdminTrainingLogs failed', e)
    return []
  }
}

async function loadRecentAssessments(learnerNameMap: Map<number, Record<string, unknown>>) {
  try {
    const raw = await getAssessments()
    const list = Array.isArray(raw) ? raw : []
    return sortByCreatedAtDesc(list as { created_at?: string }[])
      .slice(0, 5)
      .map((row) => {
        const r = row as Record<string, unknown>
        const userId = Number(r.user_id ?? 0)
        const summary = String(r.result_summary ?? '')
        const parsedRisk = parseRiskFromSummary(summary)
        return {
          id: Number(r.id ?? 0),
          userId,
          userName: resolveRowLearnerName(r, userId, learnerNameMap),
          createdAt: String(r.created_at ?? ''),
          riskLevel: parsedRisk || (r.risk_flag ? 'medium' : 'low')
        }
      })
  } catch (e) {
    console.error('[CoachDashboardView] getAssessments failed', e)
    return []
  }
}

onMounted(async () => {
  try {
    const stats = await getAdminStats()
    dashboardData.value = {
      ...dashboardData.value,
      ...mapAdminStatsToDashboard(
        stats && typeof stats === 'object' ? (stats as Record<string, unknown>) : {}
      )
    }
  } catch (e) {
    console.error('[CoachDashboardView] getAdminStats failed', e)
    dashboardData.value = {
      ...dashboardData.value,
      pendingTickets: 0,
      highRiskTickets: 0,
      todayCheckins: 0,
      totalUsers: 0
    }
  }

  let learnerNameMap = new Map<number, Record<string, unknown>>()
  try {
    const usersRaw = await getAdminUsers()
    learnerNameMap = buildLearnerNameMap(Array.isArray(usersRaw) ? usersRaw : [])
  } catch (e) {
    console.error('[CoachDashboardView] getAdminUsers failed', e)
  }

  const [pendingTicketSection, recentLogs, recentAssessments] = await Promise.all([
    loadPendingTicketSection(),
    loadRecentLogs(learnerNameMap),
    loadRecentAssessments(learnerNameMap)
  ])

  dashboardData.value = {
    ...dashboardData.value,
    pendingTickets: pendingTicketSection.pendingTickets,
    recentTickets: pendingTicketSection.recentTickets,
    recentLogs,
    recentAssessments
  }

  loading.value = false
})

function goToTickets() {
  router.push('/coach/tickets')
}

function goToUsers() {
  router.push('/coach/users')
}

function goToTicket(id: number) {
  router.push(`/coach/tickets/${id}`)
}

function goToUser(id: number) {
  router.push(`/coach/users/${id}`)
}
</script>

<template>
  <div class="cdv-page">
    <LoadingSkeleton v-if="loading" type="card" />

    <template v-else>
      <div class="cdv-inner">
        <div class="cdv-heading">
          <div>
            <h2 class="cdv-page-title">工作台</h2>
            <p class="cdv-page-sub">数据中心 · 实时概览</p>
          </div>
        </div>

        <div class="cdv-stats-row">
          <StatCard
            title="待处理工单"
            :value="dashboardData.pendingTickets"
            icon-type="ticket"
            :clickable="true"
            @click="goToTickets"
          />
          <StatCard
            title="高风险工单"
            :value="dashboardData.highRiskTickets"
            icon-type="warning"
            variant="danger"
            :clickable="true"
            @click="goToTickets"
          />
          <StatCard
            title="累计打卡总数"
            :value="dashboardData.todayCheckins"
            icon-type="check"
            variant="success"
          />
          <StatCard
            title="学员总数"
            :value="dashboardData.totalUsers"
            icon-type="users"
            variant="info"
            :clickable="true"
            @click="goToUsers"
          />
        </div>

        <div class="cdv-grid">
          <div class="cdv-card">
            <div class="cdv-card-head">
              <h3 class="cdv-card-title">
                <span class="cdv-card-dot cdv-dot-danger" aria-hidden="true" />
                待处理工单
              </h3>
              <button class="cdv-view-all" type="button" @click="goToTickets">
                <span>查看全部</span>
                <span class="cdv-arrow-wrap" aria-hidden="true">
                  <svg class="cdv-arrow" viewBox="0 0 24 24" fill="none">
                    <path
                      d="M5 12h14M13 6l6 6-6 6"
                      stroke="currentColor"
                      stroke-width="2.8"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                </span>
              </button>
            </div>
            <div class="cdv-card-body">
              <div v-if="dashboardData.recentTickets.length === 0" class="cdv-empty">
                <span class="cdv-empty-glyph" aria-hidden="true">T</span>
                <span>暂无待处理工单</span>
              </div>
              <div
                v-for="ticket in dashboardData.recentTickets"
                :key="ticket.id"
                class="cdv-row"
                @click="goToTicket(ticket.id)"
              >
                <div class="cdv-row-info">
                  <span class="cdv-row-title">{{ ticket.title }}</span>
                  <span class="cdv-row-meta">{{ ticket.userName }} · {{ ticket.createdAt.slice(0, 10) }}</span>
                </div>
                <RiskBadge :level="ticket.riskLevel" />
              </div>
            </div>
          </div>

          <div class="cdv-card">
            <div class="cdv-card-head">
              <h3 class="cdv-card-title">
                <span class="cdv-card-dot cdv-dot-success" aria-hidden="true" />
                最新训练日志
              </h3>
              <button class="cdv-view-all" type="button" @click="goToUsers">
                <span>查看学员</span>
                <span class="cdv-arrow-wrap" aria-hidden="true">
                  <svg class="cdv-arrow" viewBox="0 0 24 24" fill="none">
                    <path
                      d="M5 12h14M13 6l6 6-6 6"
                      stroke="currentColor"
                      stroke-width="2.8"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                </span>
              </button>
            </div>
            <div class="cdv-card-body">
              <div v-if="dashboardData.recentLogs.length === 0" class="cdv-empty">
                <span class="cdv-empty-glyph" aria-hidden="true">L</span>
                <span>暂无训练日志</span>
              </div>
              <div
                v-for="log in dashboardData.recentLogs"
                :key="log.id"
                class="cdv-row"
                @click="goToUser(log.userId)"
              >
                <div class="cdv-row-info">
                  <span class="cdv-row-title">{{ log.userName }}</span>
                  <span class="cdv-row-meta">{{ log.logDate }} · 疼痛 {{ log.painScore }}/10</span>
                </div>
                <StageTag :stage="log.stage" />
              </div>
            </div>
          </div>

          <div class="cdv-card">
            <div class="cdv-card-head">
              <h3 class="cdv-card-title">
                <span class="cdv-card-dot cdv-dot-purple" aria-hidden="true" />
                最新自测建档
              </h3>
              <button class="cdv-view-all" type="button" @click="goToUsers">
                <span>查看学员</span>
                <span class="cdv-arrow-wrap" aria-hidden="true">
                  <svg class="cdv-arrow" viewBox="0 0 24 24" fill="none">
                    <path
                      d="M5 12h14M13 6l6 6-6 6"
                      stroke="currentColor"
                      stroke-width="2.8"
                      stroke-linecap="round"
                      stroke-linejoin="round"
                    />
                  </svg>
                </span>
              </button>
            </div>
            <div class="cdv-card-body">
              <div v-if="dashboardData.recentAssessments.length === 0" class="cdv-empty">
                <span class="cdv-empty-glyph" aria-hidden="true">A</span>
                <span>暂无自测记录</span>
              </div>
              <div
                v-for="assessment in dashboardData.recentAssessments"
                :key="assessment.id"
                class="cdv-row"
                @click="goToUser(assessment.userId)"
              >
                <div class="cdv-row-info">
                  <span class="cdv-row-title">{{ assessment.userName }}</span>
                  <span class="cdv-row-meta">{{ String(assessment.createdAt).slice(0, 10) }}</span>
                </div>
                <RiskBadge :level="assessment.riskLevel" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cdv-page {
  width: 100%;
  max-width: 100%;
  display: flex;
  justify-content: center;
  align-items: flex-start;
  font-family: inherit;
  box-sizing: border-box;
}

.cdv-inner {
  width: min(1320px, calc(100% - 96px));
  max-width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
  flex-shrink: 0;
}

/* ── Heading ── */
.cdv-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  margin-bottom: 32px;
}

.cdv-page-title {
  font-family: inherit;
  font-size: 32px;
  font-weight: 800;
  color: #f8fafc;
  letter-spacing: -0.03em;
  line-height: 1.1;
  margin: 0;
}

.cdv-page-sub {
  font-size: 15px;
  color: #64748b;
  margin-top: 8px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

/* ── Stats row ── */
.cdv-stats-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 28px;
  margin-bottom: 36px;
}

@media (max-width: 1200px) {
  .cdv-stats-row {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 640px) {
  .cdv-stats-row {
    grid-template-columns: 1fr;
  }
}

/* ── Content grid ── */
.cdv-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 28px;
  align-items: stretch;
}

@media (max-width: 1200px) {
  .cdv-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 768px) {
  .cdv-grid {
    grid-template-columns: 1fr;
  }
}

/* ── Glass card ── */
.cdv-card {
  display: flex;
  flex-direction: column;
  min-height: 480px;
  background: rgba(15, 23, 42, 0.58);
  border: 1px solid rgba(148, 163, 184, 0.13);
  border-radius: 28px;
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
  box-shadow: 0 8px 32px -8px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  overflow: hidden;
}

.cdv-card > .cdv-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 72px;
  padding: 24px 28px 22px;
  background: linear-gradient(
    180deg,
    rgba(8, 18, 43, 0.99) 0%,
    rgba(6, 15, 35, 0.99) 100%
  ) !important;
  border-bottom: 1px solid rgba(125, 211, 252, 0.2) !important;
  box-shadow: inset 0 -1px 0 rgba(255, 255, 255, 0.05) !important;
  box-sizing: border-box;
  position: relative;
  z-index: 2;
  flex-shrink: 0;
}

.cdv-card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: inherit;
  font-size: 20px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0;
}

/* Dot indicators */
.cdv-card-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.cdv-dot-danger  { background: #fb7185; box-shadow: 0 0 6px rgba(251, 113, 133, 0.6); }
.cdv-dot-success { background: #34d399; box-shadow: 0 0 6px rgba(52, 211, 153, 0.6); }
.cdv-dot-purple  { background: #818cf8; box-shadow: 0 0 6px rgba(129, 140, 248, 0.6); }

.cdv-card .cdv-view-all {
  display: inline-flex;
  align-items: center;
  gap: 0;
  font-size: 14px;
  font-weight: 500;
  color: #38bdf8 !important;
  background: none !important;
  border: none !important;
  opacity: 1;
  transition: color 0.18s ease;
  white-space: nowrap;
}

.cdv-card .cdv-view-all:hover {
  color: #7dd3fc !important;
}

.cdv-card .cdv-view-all .cdv-arrow-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-left: 6px;
  flex-shrink: 0;
  background: none;
  border: none;
  box-shadow: none;
  border-radius: 0;
  padding: 0;
  transition: transform 0.18s ease;
}

.cdv-card .cdv-view-all:hover .cdv-arrow-wrap {
  transform: translateX(2px);
}

.cdv-card .cdv-view-all .cdv-arrow {
  width: 20px;
  height: 20px;
  display: block;
  color: #38bdf8;
  opacity: 1;
  flex-shrink: 0;
  transition: color 0.18s ease;
}

.cdv-card .cdv-view-all:hover .cdv-arrow {
  color: #7dd3fc;
}

.cdv-card-body {
  flex: 1;
  padding: 12px 0 20px;
}

/* ── Empty state ── */
.cdv-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 32px 20px;
  font-size: 13px;
  color: #475569;
}

.cdv-empty-glyph {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 700;
  color: #94a3b8;
  background: rgba(148, 163, 184, 0.1);
  border: 1px solid rgba(148, 163, 184, 0.14);
}

/* ── List row ── */
.cdv-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  min-height: 64px;
  padding: 16px 28px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.07);
  cursor: pointer;
  transition: background 0.15s ease;
}

.cdv-row:last-child {
  border-bottom: none;
}

.cdv-row:hover {
  background: rgba(148, 163, 184, 0.06);
}

.cdv-row-info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.cdv-row-title {
  font-size: 16px;
  font-weight: 600;
  color: #e2e8f0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cdv-row-meta {
  font-size: 14px;
  color: #64748b;
}

/* 列表内 badge 放大（仅工作台） */
.cdv-row :deep(.risk-badge),
.cdv-row :deep(.stage-tag) {
  height: 28px;
  padding: 0 12px;
  font-size: 13px;
  font-weight: 600;
}

.cdv-row :deep(.level-high) {
  background-color: rgba(251, 113, 133, 0.18);
  color: #fda4af;
  border: 1px solid rgba(251, 113, 133, 0.35);
}

.cdv-row :deep(.level-medium) {
  background-color: rgba(251, 191, 36, 0.14);
  color: #fcd34d;
  border: 1px solid rgba(251, 191, 36, 0.3);
}

.cdv-row :deep(.level-low) {
  background-color: rgba(148, 163, 184, 0.12);
  color: #94a3b8;
  border: 1px solid rgba(148, 163, 184, 0.2);
}

.cdv-row :deep(.stage-protect) {
  background-color: rgba(251, 191, 36, 0.15);
  color: #fcd34d;
  border: 1px solid rgba(251, 191, 36, 0.28);
}

.cdv-row :deep(.stage-recover) {
  background-color: rgba(52, 211, 153, 0.14);
  color: #6ee7b7;
  border: 1px solid rgba(52, 211, 153, 0.28);
}

.cdv-row :deep(.stage-strengthen) {
  background-color: rgba(56, 189, 248, 0.14);
  color: #7dd3fc;
  border: 1px solid rgba(56, 189, 248, 0.28);
}

.cdv-row :deep(.stage-return) {
  background-color: rgba(129, 140, 248, 0.14);
  color: #a5b4fc;
  border: 1px solid rgba(129, 140, 248, 0.28);
}

@media (max-width: 1024px) {
  .cdv-inner {
    width: min(1320px, calc(100% - 48px));
  }

  .cdv-page-title {
    font-size: 26px;
  }

  .cdv-card {
    min-height: 440px;
  }
}

@media (max-width: 640px) {
  .cdv-inner {
    width: calc(100% - 32px);
  }
}
</style>
