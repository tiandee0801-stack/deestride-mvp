<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CampAccessPanel from '@/components/camps/CampAccessPanel.vue'
import TrainingDeliveryPanel from '@/components/delivery/TrainingDeliveryPanel.vue'
import StageTag from '@/components/common/StageTag.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import PainScoreBadge from '@/components/common/PainScoreBadge.vue'
import CompletionTag from '@/components/common/CompletionTag.vue'
import TicketStatusTag from '@/components/common/TicketStatusTag.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import CalendarView from '@/components/cards/CalendarView.vue'
import { getAdminUserDetail, getAdminTrainingLogs, getRiskTickets, getRetrievalLogs, getUserContextSummary } from '@/api/admin'
import {
  parseInstabilityStatusFromRow,
  parseSwellingChangeFromRow,
  type LearnerContextSummary,
  type RetrievalLogListItem,
  type RetrievalLogSourceSummary
} from '@/api/types'
import { getCheckins } from '@/api/checkins'
import { getAssessments } from '@/api/assessments'
import { formatAssessmentType, formatRelatedType } from '@/utils/coachDisplayLabels'

const route = useRoute()
const router = useRouter()

const LOADING_DELAY_MS = 300

const loading = ref(true)
const showLoading = ref(false)
let loadingTimer: ReturnType<typeof setTimeout> | undefined
const activeTab = ref('overview')
const userData = ref<any>(null)
const retrievalLogs = ref<RetrievalLogListItem[]>([])
const retrievalLogsLoading = ref(false)
const retrievalLogsError = ref(false)
const contextSummary = ref<LearnerContextSummary | null>(null)
const contextSummaryLoading = ref(false)
const contextSummaryError = ref(false)

type StageValue = 'protect' | 'recover' | 'strengthen' | 'return'
type RiskLevel = 'high' | 'medium' | 'low'
type TicketStatus = 'pending' | 'processing' | 'closed'

const tabs = [
  { key: 'overview', label: '概览' },
  { key: 'delivery', label: '课程与训练' },
  { key: 'assessment', label: '自测建档' },
  { key: 'checkins', label: '打卡记录' },
  { key: 'logs', label: '训练日志' },
  { key: 'chat', label: '聊天记录' },
  { key: 'tickets', label: '工单' },
  { key: 'videos', label: '视频' },
  { key: 'notes', label: '备注' }
]

const swellingLabels: Record<string, string> = {
  none: '无',
  reduced: '减轻',
  increased: '加重'
}

const instabilityLabels: Record<string, string> = {
  none: '无',
  slight: '轻微',
  obvious: '明显'
}

const completionLabels: Record<string, string> = {
  completed: '全部完成',
  partial: '部分完成',
  incomplete: '未完成'
}

const answerTypeLabels: Record<string, string> = {
  faq_direct: 'FAQ 直答',
  rag_answer: '知识库回答',
  risk_warning: '风险提醒',
  fallback: '安全兜底'
}

const retrievalMethodLabels: Record<string, string> = {
  qa: 'FAQ 匹配',
  lexical_chunk: '知识库检索',
  risk_rule: '风险规则',
  safe_llm_fallback: '安全兜底'
}

const ticketStatusLabels: Record<string, string> = {
  open: '待处理',
  pending: '待处理',
  processing: '处理中',
  closed: '已关闭',
  replied: '已回复'
}

const MISSING_FIELD_LABELS: Record<string, string> = {
  latest_checkin: '最近打卡',
  latest_training_log: '最近训练反馈',
  latest_assessment: '最近自测',
  latest_coach_reply: '最近教练反馈',
  today_plan: '今日训练安排',
  current_stage: '当前阶段',
  user: '学员信息'
}

function completionPillClass(status: string): string {
  if (status === 'completed') return 'is-success'
  if (status === 'partial') return 'is-warn'
  if (status === 'incomplete') return 'is-danger'
  return 'is-neutral'
}

function painPillClass(score: number): string {
  const n = Number(score)
  if (n >= 6) return 'is-pain-high'
  if (n >= 3) return 'is-pain-mid'
  return 'is-pain-low'
}

function normalizeRiskValue(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (typeof value === 'boolean') return value ? 'yes' : 'no'
  if (typeof value === 'number') return String(value)
  return String(value).trim().toLowerCase()
}

function isNoneValue(value: unknown): boolean {
  const normalized = normalizeRiskValue(value)
  if (!normalized) return true
  const noneKeys = [
    'none',
    'no',
    'n',
    '0',
    'false',
    '无',
    '没有',
    '未见',
    '正常',
    '否'
  ]
  return noneKeys.includes(normalized)
}

function matchesRiskKeyword(value: unknown, keywords: string[]): boolean {
  const normalized = normalizeRiskValue(value)
  const raw = value === null || value === undefined ? '' : String(value).trim()
  return keywords.some((keyword) => {
    const key = keyword.toLowerCase()
    return normalized === key || raw === keyword || raw.toLowerCase() === key
  })
}

function getSwellingPillClass(value: unknown): string {
  if (isNoneValue(value)) return 'is-neutral'

  if (
    matchesRiskKeyword(value, [
      'reduced',
      'slight',
      '轻微',
      '减轻'
    ])
  ) {
    return 'is-warn'
  }

  if (
    matchesRiskKeyword(value, [
      'increased',
      'obvious',
      '加重',
      '明显',
      '有',
      '中度',
      '重度',
      '严重',
      'true',
      '1',
      'yes',
      'y'
    ])
  ) {
    return 'is-danger'
  }

  return 'is-warn'
}

function getInstabilityPillClass(value: unknown): string {
  if (isNoneValue(value)) return 'is-neutral'

  if (matchesRiskKeyword(value, ['slight', '轻微', 'reduced', '减轻'])) {
    return 'is-warn'
  }

  if (
    matchesRiskKeyword(value, [
      'obvious',
      '明显',
      '有',
      '中度',
      '重度',
      '严重',
      'increased',
      '加重',
      'true',
      '1',
      'yes',
      'y'
    ])
  ) {
    return 'is-danger'
  }

  return 'is-danger'
}

function mapCurrentStage(stage?: string): StageValue {
  if (!stage) return 'recover'
  if (
    stage === 'protect' ||
    stage === 'recover' ||
    stage === 'strengthen' ||
    stage === 'return'
  ) {
    return stage
  }
  if (stage.includes('保护')) return 'protect'
  if (stage.includes('基础') || stage.includes('恢复')) return 'recover'
  if (stage.includes('强化') || stage.includes('力量')) return 'strengthen'
  if (stage.includes('重返') || stage.includes('回归') || stage.includes('返场')) {
    return 'return'
  }
  return 'recover'
}

function mapStageFromTitle(title?: string): StageValue | null {
  const t = title ?? ''
  if (!t) return null
  if (t.includes('保护')) return 'protect'
  if (t.includes('恢复')) return 'recover'
  if (t.includes('强化') || t.includes('力量')) return 'strengthen'
  if (t.includes('重返') || t.includes('回归') || t.includes('返场')) return 'return'
  return null
}

function parseCompletionStatusFromRow(
  row: Record<string, unknown>
): 'completed' | 'partial' | 'incomplete' {
  const value = String(row.completion_status ?? row.completionStatus ?? 'completed')
  if (value === 'completed' || value === 'partial' || value === 'incomplete') {
    return value
  }
  return 'completed'
}

function resolveTrainingLogStage(
  row: Record<string, unknown>,
  title: string,
  currentStage: StageValue
): StageValue {
  const raw = row.stage
  if (
    raw === 'protect' ||
    raw === 'recover' ||
    raw === 'strengthen' ||
    raw === 'return'
  ) {
    return raw
  }
  const fromTitle = mapStageFromTitle(title)
  if (fromTitle) return fromTitle
  return currentStage
}

function mapRiskLevel(level?: string): RiskLevel {
  if (level === 'high') return 'high'
  if (level === 'medium') return 'medium'
  if (level === 'low' || level === 'normal') return 'low'
  return 'low'
}

function dateFromIso(iso: unknown): string {
  if (typeof iso !== 'string' || !iso) return ''
  return iso.slice(0, 10)
}

function parseCheckinBusinessDate(row: Record<string, unknown>): string {
  const fromSnake = row.checkin_date
  if (typeof fromSnake === 'string' && fromSnake.trim()) {
    return fromSnake.slice(0, 10)
  }
  const fromCamel = row.checkinDate
  if (typeof fromCamel === 'string' && fromCamel.trim()) {
    return fromCamel.slice(0, 10)
  }
  const fromDate = row.date
  if (typeof fromDate === 'string' && fromDate.trim()) {
    return fromDate.slice(0, 10)
  }
  return dateFromIso(row.created_at)
}

function mapTicketStatus(status: string): TicketStatus {
  if (status === 'closed') return 'closed'
  if (status === 'processing') return 'processing'
  if (status === 'open') return 'pending'
  return 'pending'
}

function parseStageFromSummary(summary: string): StageValue | null {
  if (!summary) return null
  const m = summary.match(/推荐阶段[：:]\s*(protect|recover|strengthen|return)/i)
  if (m) return m[1].toLowerCase() as StageValue
  if (/保护期|保护/.test(summary)) return 'protect'
  if (/强化期|强化|力量/.test(summary)) return 'strengthen'
  if (/重返期|重返|回归|返场/.test(summary)) return 'return'
  if (/恢复期|基础恢复|恢复/.test(summary)) return 'recover'
  return null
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

function parsePainScoreFromSummary(summary: string): number | null {
  if (!summary) return null
  const m = summary.match(/疼痛评分[：:]\s*(\d+)(?:\s*\/\s*10)?/i)
  if (!m) return null
  const n = Number(m[1])
  return Number.isNaN(n) ? null : n
}

function inferRiskFromPainScore(score: number): RiskLevel {
  if (score >= 7) return 'high'
  if (score >= 4) return 'medium'
  return 'low'
}

type SummaryFieldKey = 'stage' | 'risk' | 'pain' | 'text'

type SummaryFieldRow = {
  label: string
  value: string
  key: SummaryFieldKey
}

const STAGE_SUMMARY_LABELS: Record<string, string> = {
  protect: '保护期',
  recover: '恢复期',
  strengthen: '强化期',
  return: '重返期'
}

const RISK_SUMMARY_LABELS: Record<string, string> = {
  high: '高风险',
  medium: '中风险',
  low: '低风险',
  normal: '低风险'
}

function parseResultSummaryFields(summary: string): SummaryFieldRow[] {
  if (!summary.trim()) return []
  return summary
    .split('；')
    .map((part) => {
      const idx = part.search(/[：:]/)
      if (idx === -1) {
        return { label: part.trim(), value: '', key: 'text' as const }
      }
      const label = part.slice(0, idx).trim()
      const value = part.slice(idx + 1).trim()
      let key: SummaryFieldKey = 'text'
      if (label.includes('推荐阶段') || label === '阶段') key = 'stage'
      else if (label.includes('风险等级') || label.includes('风险')) key = 'risk'
      else if (label.includes('疼痛评分') || label.includes('疼痛')) key = 'pain'
      return { label, value, key }
    })
    .filter((row) => row.label)
}

function formatSummaryValue(row: SummaryFieldRow): string {
  const raw = row.value.trim()
  if (!raw) return '—'
  if (row.key === 'stage') {
    const stageKey = raw.toLowerCase()
    return STAGE_SUMMARY_LABELS[stageKey] || raw
  }
  if (row.key === 'risk') {
    const riskKey = raw.toLowerCase()
    return RISK_SUMMARY_LABELS[riskKey] || raw
  }
  return raw
}

function mapBackendCheckin(row: Record<string, unknown>, currentStage: StageValue) {
  const checkinDate = parseCheckinBusinessDate(row)
  return {
    id: Number(row.id ?? 0),
    checkinDate,
    date: checkinDate,
    painScore: Number(row.pain_score ?? 0),
    note: row.note != null ? String(row.note) : undefined,
    riskLevel: mapRiskLevel(String(row.risk_level ?? '')),
    userId: Number(row.user_id ?? 0),
    stage: currentStage,
    createdAt: String(row.created_at ?? '')
  }
}

function mapBackendAssessment(
  row: Record<string, unknown>,
  fallbackStage: StageValue,
  userCreatedAt: string
) {
  const resultSummary = String(row.result_summary ?? '')
  const rowScore = Number(row.score ?? 0)
  const parsedPain = parsePainScoreFromSummary(resultSummary)
  const painScore = parsedPain != null ? parsedPain : rowScore

  const parsedStage = parseStageFromSummary(resultSummary)
  const recommendedStage = parsedStage ?? fallbackStage

  const parsedRisk = parseRiskFromSummary(resultSummary)
  let riskLevel: RiskLevel
  if (parsedRisk) {
    riskLevel = parsedRisk
  } else if (painScore > 0 || rowScore > 0) {
    riskLevel = inferRiskFromPainScore(painScore)
  } else if (row.risk_flag) {
    riskLevel = 'medium'
  } else {
    riskLevel = 'low'
  }

  return {
    id: Number(row.id ?? 0),
    userId: Number(row.user_id ?? 0),
    injurySide: 'right',
    injuryDate: dateFromIso(row.created_at) || userCreatedAt,
    hadSurgery: false,
    currentPainScore: painScore,
    score: painScore,
    recommendedStage,
    riskLevel,
    resultSummary,
    createdAt: String(row.created_at ?? '')
  }
}

function mapBackendTrainingLog(row: Record<string, unknown>, currentStage: StageValue) {
  const logDate = dateFromIso(row.created_at)
  const title = String(row.title ?? '')
  const body = row.content != null ? String(row.content) : ''
  const content = [title, body].filter(Boolean).join('\n\n') || body
  const painScore =
    row.pain_after != null
      ? Number(row.pain_after)
      : row.pain_before != null
        ? Number(row.pain_before)
        : 0

  return {
    id: Number(row.id ?? 0),
    logDate,
    title,
    content,
    stage: resolveTrainingLogStage(row, title, currentStage),
    completionStatus: parseCompletionStatusFromRow(row),
    painScore,
    userId: Number(row.user_id ?? 0),
    swellingChange: parseSwellingChangeFromRow(row),
    instabilityStatus: parseInstabilityStatusFromRow(row),
    fatigueLever: 0,
    needCoachReview: false,
    riskLevel: 'low',
    createdAt: String(row.created_at ?? '')
  }
}

function mapBackendTicket(row: Record<string, unknown>) {
  const createdAt =
    typeof row.created_at === 'string'
      ? row.created_at
      : String(row.created_at ?? '')
  const updatedAt =
    typeof row.updated_at === 'string'
      ? row.updated_at
      : String(row.updated_at ?? '')

  return {
    id: Number(row.id ?? 0),
    userId: Number(row.user_id ?? 0),
    title: String(row.title ?? ''),
    description: row.description != null ? String(row.description) : undefined,
    riskLevel: mapRiskLevel(String(row.risk_level ?? '')),
    status: mapTicketStatus(String(row.status ?? '')),
    createdAt,
    updatedAt
  }
}

function sortByCreatedAtDesc<T extends { createdAt?: string }>(items: T[]): T[] {
  return [...items].sort(
    (a, b) => new Date(b.createdAt || 0).getTime() - new Date(a.createdAt || 0).getTime()
  )
}

async function fetchMappedList<T>(
  label: string,
  fetcher: () => Promise<unknown>,
  mapper: (row: Record<string, unknown>) => T
): Promise<T[]> {
  try {
    const raw = await fetcher()
    const list = Array.isArray(raw) ? raw : []
    return list.map((row) => mapper(row as Record<string, unknown>))
  } catch (e) {
    console.error(`[UserDetailView] ${label} failed`, e)
    return []
  }
}

function mapBackendUserDetail(payload: Record<string, unknown>) {
  const userRaw = payload.user as Record<string, unknown> | undefined
  if (!userRaw?.id) return null

  const id = Number(userRaw.id)
  const nickname = userRaw.nickname != null ? String(userRaw.nickname) : ''
  const currentStage = mapCurrentStage(
    userRaw.current_stage != null ? String(userRaw.current_stage) : undefined
  )

  const latestCheckinRaw = payload.latest_checkin as
    | Record<string, unknown>
    | null
    | undefined
  const latestAssessmentRaw = payload.latest_assessment as
    | Record<string, unknown>
    | null
    | undefined
  const latestLogRaw = payload.latest_training_log as
    | Record<string, unknown>
    | null
    | undefined
  const countsRaw = (payload.counts as Record<string, unknown>) || {}

  const riskLevel = latestCheckinRaw
    ? mapRiskLevel(String(latestCheckinRaw.risk_level ?? ''))
    : 'low'

  const userCreatedAt = dateFromIso(userRaw.created_at)

  let recentCheckin: Record<string, unknown> | null = null
  if (latestCheckinRaw) {
    const checkinDate = parseCheckinBusinessDate(latestCheckinRaw)
    const painScore = Number(latestCheckinRaw.pain_score ?? 0)
    recentCheckin = {
      id: Number(latestCheckinRaw.id ?? 0),
      checkinDate,
      date: checkinDate,
      painScore,
      note: latestCheckinRaw.note != null ? String(latestCheckinRaw.note) : undefined,
      riskLevel: mapRiskLevel(String(latestCheckinRaw.risk_level ?? ''))
    }
  }

  let recentLog: Record<string, unknown> | null = null
  if (latestLogRaw) {
    recentLog = mapBackendTrainingLog(latestLogRaw, currentStage)
  }

  let assessment: Record<string, unknown> | null = null
  if (latestAssessmentRaw) {
    assessment = mapBackendAssessment(latestAssessmentRaw, currentStage, userCreatedAt)
  }

  return {
    user: {
      id,
      username: nickname || `学员 #${id}`,
      phone: userRaw.phone != null ? String(userRaw.phone) : '',
      currentStage,
      riskLevel
    },
    stats: {
      totalCheckins: Number(countsRaw.checkins ?? 0),
      consecutiveCheckins: 0,
      totalLogs: Number(countsRaw.training_logs ?? 0),
      totalAssessments: Number(countsRaw.assessments ?? 0)
    },
    recentCheckin,
    recentLog,
    assessment,
    checkins: [],
    logs: [],
    tickets: [],
    videos: [],
    pendingTickets: [],
    assessments: []
  }
}

function beginLoading() {
  loading.value = true
  showLoading.value = false
  if (loadingTimer) clearTimeout(loadingTimer)
  loadingTimer = setTimeout(() => {
    if (loading.value) showLoading.value = true
  }, LOADING_DELAY_MS)
}

function endLoading() {
  loading.value = false
  showLoading.value = false
  if (loadingTimer) {
    clearTimeout(loadingTimer)
    loadingTimer = undefined
  }
}

onMounted(async () => {
  beginLoading()
  try {
    const id = Number(route.params.id)
    if (!id) {
      userData.value = null
      return
    }

    const raw = await getAdminUserDetail(id)
    const base = mapBackendUserDetail(raw as Record<string, unknown>)
    if (!base) {
      userData.value = null
      return
    }

    const currentStage = base.user.currentStage as StageValue
    const userCreatedAt = dateFromIso(
      (raw as Record<string, unknown>).user &&
        ((raw as Record<string, unknown>).user as Record<string, unknown>).created_at
    )

    const [checkins, assessments, logs, tickets] = await Promise.all([
      fetchMappedList('getCheckins', () => getCheckins({ user_id: id }), (row) =>
        mapBackendCheckin(row, currentStage)
      ),
      fetchMappedList('getAssessments', () => getAssessments({ user_id: id }), (row) =>
        mapBackendAssessment(row, currentStage, userCreatedAt)
      ),
      fetchMappedList('getAdminTrainingLogs', () => getAdminTrainingLogs({ user_id: id }), (row) =>
        mapBackendTrainingLog(row, currentStage)
      ),
      fetchMappedList('getRiskTickets', () => getRiskTickets({ user_id: id }), (row) =>
        mapBackendTicket(row)
      )
    ])

    const sortedCheckins = sortByCreatedAtDesc(checkins)
    const sortedAssessments = sortByCreatedAtDesc(assessments)
    const sortedLogs = sortByCreatedAtDesc(logs)
    const sortedTickets = sortByCreatedAtDesc(tickets)

    userData.value = {
      ...base,
      checkins: sortedCheckins,
      assessments: sortedAssessments,
      assessment: sortedAssessments[0] ?? base.assessment,
      logs: sortedLogs,
      tickets: sortedTickets,
      pendingTickets: sortedTickets.filter((t) => t.status !== 'closed'),
      videos: []
    }

    void loadRetrievalLogs(id)
    void loadContextSummary(id)
  } catch (e) {
    console.error('[UserDetailView] getAdminUserDetail failed', e)
    userData.value = null
  } finally {
    endLoading()
  }
})

onUnmounted(() => {
  if (loadingTimer) clearTimeout(loadingTimer)
})

function goBack() {
  router.push('/coach/users')
}

function formatDate(dateStr: string) {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function formatDateTime(dateStr: string) {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  if (Number.isNaN(date.getTime())) return dateStr.slice(0, 16).replace('T', ' ')
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  const hh = String(date.getHours()).padStart(2, '0')
  const mm = String(date.getMinutes()).padStart(2, '0')
  return `${y}-${m}-${d} ${hh}:${mm}`
}

function formatAnswerType(value?: string | null): string {
  if (!value) return '—'
  return answerTypeLabels[value] || value
}

function formatRetrievalMethod(value?: string | null): string {
  if (!value) return '—'
  return retrievalMethodLabels[value] || value
}

function formatIntent(value?: string | null): string {
  if (!value || !value.trim()) return '未识别'
  return value
}

function formatRiskLevelLabel(value?: string | null): string {
  if (!value || !value.trim()) return '无'
  const v = value.toLowerCase()
  if (v === 'high' || v === 'emergency') return '高'
  if (v === 'medium') return '中'
  if (v === 'low' || v === 'normal') return '低'
  return value
}

function formatSimilarityScore(value?: number | null): string {
  if (value == null || Number.isNaN(Number(value))) return '—'
  return Number(value).toFixed(2)
}

function formatTicketStatusLabel(value?: string | null): string {
  if (!value) return ''
  return ticketStatusLabels[value] || value
}

function formatSourceSummary(source: RetrievalLogSourceSummary): string {
  const title = source.title || '未知来源'
  if (source.type === 'faq') return `FAQ：${title}`
  if (source.type === 'knowledge') {
    return source.section ? `知识库：${title} / ${source.section}` : `知识库：${title}`
  }
  if (source.type === 'risk_rule') return `风险规则：${title}`
  return `来源：${title}`
}

async function loadRetrievalLogs(userId: number) {
  retrievalLogsLoading.value = true
  retrievalLogsError.value = false
  try {
    retrievalLogs.value = await getRetrievalLogs({
      user_id: userId,
      limit: 50,
      offset: 0
    })
  } catch (e) {
    console.error('[UserDetailView] getRetrievalLogs failed', e)
    retrievalLogsError.value = true
    retrievalLogs.value = []
  } finally {
    retrievalLogsLoading.value = false
  }
}

async function loadContextSummary(userId: number) {
  contextSummaryLoading.value = true
  contextSummaryError.value = false
  try {
    contextSummary.value = await getUserContextSummary(userId)
  } catch (e) {
    console.error('[UserDetailView] getUserContextSummary failed', e)
    contextSummaryError.value = true
    contextSummary.value = null
  } finally {
    contextSummaryLoading.value = false
  }
}

function formatContextStageLabel(stage?: string | null): string {
  if (!stage || !stage.trim()) return '未设置'
  const s = stage.trim()
  if (s === 'protect' || s.includes('保护')) return '保护期'
  if (s === 'recover' || s.includes('恢复') || s.includes('基础')) return '恢复期'
  if (s === 'strengthen' || s.includes('强化') || s.includes('力量')) return '强化期'
  if (s === 'return' || s.includes('重返') || s.includes('回归')) return '重返期'
  return s
}

function formatContextTrainingDay(day?: number | null): string {
  if (day == null || Number.isNaN(Number(day))) return '未设置'
  return `第 ${Number(day)} 天`
}

function formatContextRiskLevel(value?: string | null): string {
  if (!value || !value.trim()) return '无'
  const v = value.toLowerCase()
  if (v === 'high' || v === 'emergency') return '高'
  if (v === 'medium') return '中'
  if (v === 'low' || v === 'normal') return '低'
  return value
}

function formatMissingFieldLabel(field: string): string {
  return MISSING_FIELD_LABELS[field] || field
}

const userAvatarLetter = computed(() => {
  const name = userData.value?.user?.username?.trim()
  if (!name) return 'U'
  const ch = name.charAt(0)
  return /[a-zA-Z]/.test(ch) ? ch.toUpperCase() : ch
})
</script>

<template>
  <div class="cdv-page">
    <div class="cdv-inner">
      <button class="back-btn" @click="goBack">← 返回学员列表</button>

        <div
          v-if="showLoading"
          class="coach-detail-loading-soft"
          aria-live="polite"
        >
          加载中...
        </div>

        <template v-else-if="!loading">
        <template v-if="userData">
          <!-- User Header -->
          <div class="user-header cdv-glass">
            <div class="user-avatar cdv-avatar" aria-hidden="true">{{ userAvatarLetter }}</div>
            <div class="user-info">
              <h2 class="user-name">{{ userData.user.username }}</h2>
              <div class="user-meta">
                <StageTag v-if="userData.user.currentStage" :stage="userData.user.currentStage" />
                <RiskBadge :level="userData.user.riskLevel || 'low'" />
                <span class="meta-text">{{ userData.user.phone || '未绑定手机' }}</span>
              </div>
            </div>
            <div class="user-stats">
              <div class="stat">
                <span class="stat-value">{{ userData.stats.totalCheckins }}</span>
                <span class="stat-label">累计打卡</span>
              </div>
              <div class="stat">
                <span class="stat-value">{{ userData.stats.consecutiveCheckins }}</span>
                <span class="stat-label">连续打卡</span>
              </div>
              <div class="stat">
                <span class="stat-value">{{ userData.stats.totalLogs }}</span>
                <span class="stat-label">训练日志</span>
              </div>
            </div>
          </div>

          <CampAccessPanel :key="Number(route.params.id)" :learner-id="Number(route.params.id)" />

          <!-- Tabs -->
          <div class="tabs">
            <button
              v-for="tab in tabs"
              :key="tab.key"
              :class="['tab', { active: activeTab === tab.key }]"
              @click="activeTab = tab.key"
            >
              {{ tab.label }}
            </button>
          </div>

          <!-- Tab Content -->
          <div class="tab-content">
            <!-- Overview Tab -->
            <template v-if="activeTab === 'overview'">
              <div v-if="contextSummaryLoading" class="overview-panel cdv-glass">
                <p class="empty-hint">正在加载学员上下文摘要…</p>
              </div>
              <div v-else-if="contextSummaryError" class="overview-panel cdv-glass is-error">
                <p class="empty-hint">学员上下文摘要加载失败，请稍后重试</p>
              </div>
              <div v-else-if="contextSummary" class="overview-layout">
                <section class="overview-panel cdv-glass">
                  <h3 class="overview-panel-title">学员上下文摘要</h3>
                  <div class="overview-kv-grid overview-kv-grid--metrics">
                    <div class="overview-kv-item">
                      <span class="overview-kv-label">当前阶段</span>
                      <span class="overview-kv-value overview-kv-value--accent">{{
                        formatContextStageLabel(contextSummary.user.current_stage)
                      }}</span>
                    </div>
                    <div class="overview-kv-item">
                      <span class="overview-kv-label">训练天数</span>
                      <span class="overview-kv-value overview-kv-value--accent">{{
                        formatContextTrainingDay(contextSummary.user.training_day)
                      }}</span>
                    </div>
                    <div class="overview-kv-item overview-kv-item--wide">
                      <span class="overview-kv-label">风险信号</span>
                      <span class="overview-kv-value">{{
                        contextSummary.risk_signal_summary || '—'
                      }}</span>
                    </div>
                  </div>
                </section>

                <section class="overview-panel cdv-glass">
                  <h3 class="overview-panel-title">教练摘要</h3>
                  <ul
                    v-if="contextSummary.coach_summary.length > 0"
                    class="overview-text-list"
                  >
                    <li
                      v-for="(line, idx) in contextSummary.coach_summary"
                      :key="`coach-summary-${idx}`"
                    >
                      {{ line }}
                    </li>
                  </ul>
                  <p v-else class="empty-hint">暂无系统摘要</p>
                </section>

                <section class="overview-panel cdv-glass">
                  <h3 class="overview-panel-title">今日安排提示</h3>
                  <p class="overview-body-text">
                    {{
                      contextSummary.today_plan_summary ||
                        '当前系统没有找到明确的今日训练安排'
                    }}
                  </p>
                </section>

                <div class="overview-panel-grid">
                  <section class="overview-panel cdv-glass">
                    <h3 class="overview-panel-title">最近打卡</h3>
                    <dl
                      v-if="contextSummary.latest_checkin"
                      class="overview-kv-list"
                    >
                      <div v-if="contextSummary.latest_checkin.checkin_date" class="overview-kv-row">
                        <dt class="overview-kv-label">日期</dt>
                        <dd class="overview-kv-value">{{ contextSummary.latest_checkin.checkin_date }}</dd>
                      </div>
                      <div
                        v-if="contextSummary.latest_checkin.pain_score != null"
                        class="overview-kv-row"
                      >
                        <dt class="overview-kv-label">疼痛评分</dt>
                        <dd class="overview-kv-value">
                          <PainScoreBadge :score="contextSummary.latest_checkin.pain_score" />
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_checkin.mood" class="overview-kv-row">
                        <dt class="overview-kv-label">情绪</dt>
                        <dd class="overview-kv-value">{{ contextSummary.latest_checkin.mood }}</dd>
                      </div>
                      <div v-if="contextSummary.latest_checkin.risk_level" class="overview-kv-row">
                        <dt class="overview-kv-label">风险等级</dt>
                        <dd class="overview-kv-value overview-kv-value--accent">
                          {{ formatContextRiskLevel(contextSummary.latest_checkin.risk_level) }}
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_checkin.note" class="overview-kv-row">
                        <dt class="overview-kv-label">备注</dt>
                        <dd class="overview-kv-value overview-kv-value--block">
                          {{ contextSummary.latest_checkin.note }}
                        </dd>
                      </div>
                    </dl>
                    <p v-else class="empty-hint">暂无最近打卡</p>
                  </section>

                  <section class="overview-panel cdv-glass">
                    <h3 class="overview-panel-title">最近训练反馈</h3>
                    <dl
                      v-if="contextSummary.latest_training_log"
                      class="overview-kv-list"
                    >
                      <div v-if="contextSummary.latest_training_log.title" class="overview-kv-row">
                        <dt class="overview-kv-label">标题</dt>
                        <dd class="overview-kv-value">{{ contextSummary.latest_training_log.title }}</dd>
                      </div>
                      <div
                        v-if="
                          contextSummary.latest_training_log.pain_before != null ||
                          contextSummary.latest_training_log.pain_after != null
                        "
                        class="overview-kv-row"
                      >
                        <dt class="overview-kv-label">疼痛</dt>
                        <dd class="overview-kv-value overview-kv-value--accent">
                          {{ contextSummary.latest_training_log.pain_before ?? '—' }}
                          →
                          {{ contextSummary.latest_training_log.pain_after ?? '—' }}
                        </dd>
                      </div>
                      <div
                        v-if="contextSummary.latest_training_log.swelling_change"
                        class="overview-kv-row"
                      >
                        <dt class="overview-kv-label">肿胀</dt>
                        <dd class="overview-kv-value">
                          {{
                            swellingLabels[contextSummary.latest_training_log.swelling_change] ||
                              contextSummary.latest_training_log.swelling_change
                          }}
                        </dd>
                      </div>
                      <div
                        v-if="contextSummary.latest_training_log.instability_status"
                        class="overview-kv-row"
                      >
                        <dt class="overview-kv-label">稳定性</dt>
                        <dd class="overview-kv-value">
                          {{
                            instabilityLabels[
                              contextSummary.latest_training_log.instability_status
                            ] || contextSummary.latest_training_log.instability_status
                          }}
                        </dd>
                      </div>
                      <div
                        v-if="contextSummary.latest_training_log.completion_status"
                        class="overview-kv-row"
                      >
                        <dt class="overview-kv-label">完成度</dt>
                        <dd class="overview-kv-value">
                          {{
                            completionLabels[
                              contextSummary.latest_training_log.completion_status
                            ] || contextSummary.latest_training_log.completion_status
                          }}
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_training_log.content" class="overview-kv-row">
                        <dt class="overview-kv-label">反馈</dt>
                        <dd class="overview-kv-value overview-kv-value--block">
                          {{ contextSummary.latest_training_log.content }}
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_training_log.created_at" class="overview-kv-row">
                        <dt class="overview-kv-label">时间</dt>
                        <dd class="overview-kv-value">
                          {{ formatDateTime(contextSummary.latest_training_log.created_at) }}
                        </dd>
                      </div>
                    </dl>
                    <p v-else class="empty-hint">暂无训练反馈</p>
                  </section>

                  <section class="overview-panel cdv-glass">
                    <h3 class="overview-panel-title">最近自测</h3>
                    <dl
                      v-if="contextSummary.latest_assessment"
                      class="overview-kv-list"
                    >
                      <div v-if="contextSummary.latest_assessment.assessment_type" class="overview-kv-row">
                        <dt class="overview-kv-label">类型</dt>
                        <dd class="overview-kv-value">{{ formatAssessmentType(contextSummary.latest_assessment.assessment_type) }}</dd>
                      </div>
                      <div v-if="contextSummary.latest_assessment.score != null" class="overview-kv-row">
                        <dt class="overview-kv-label">评分</dt>
                        <dd class="overview-kv-value overview-kv-value--accent">
                          {{ contextSummary.latest_assessment.score }}
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_assessment.result_summary" class="overview-kv-row">
                        <dt class="overview-kv-label">摘要</dt>
                        <dd class="overview-kv-value overview-kv-value--block">
                          {{ contextSummary.latest_assessment.result_summary }}
                        </dd>
                      </div>
                      <div class="overview-kv-row">
                        <dt class="overview-kv-label">风险标记</dt>
                        <dd class="overview-kv-value overview-kv-value--accent">
                          {{ contextSummary.latest_assessment.risk_flag ? '是' : '否' }}
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_assessment.created_at" class="overview-kv-row">
                        <dt class="overview-kv-label">时间</dt>
                        <dd class="overview-kv-value">
                          {{ formatDateTime(contextSummary.latest_assessment.created_at) }}
                        </dd>
                      </div>
                    </dl>
                    <p v-else class="empty-hint">暂无自测记录</p>
                  </section>

                  <section class="overview-panel cdv-glass">
                    <h3 class="overview-panel-title">最近教练反馈</h3>
                    <dl
                      v-if="contextSummary.latest_coach_reply"
                      class="overview-kv-list"
                    >
                      <div v-if="contextSummary.latest_coach_reply.coach_name" class="overview-kv-row">
                        <dt class="overview-kv-label">教练</dt>
                        <dd class="overview-kv-value">{{ contextSummary.latest_coach_reply.coach_name }}</dd>
                      </div>
                      <div v-if="contextSummary.latest_coach_reply.related_type" class="overview-kv-row">
                        <dt class="overview-kv-label">关联类型</dt>
                        <dd class="overview-kv-value">{{ formatRelatedType(contextSummary.latest_coach_reply.related_type) }}</dd>
                      </div>
                      <div v-if="contextSummary.latest_coach_reply.content" class="overview-kv-row">
                        <dt class="overview-kv-label">内容</dt>
                        <dd class="overview-kv-value overview-kv-value--block">
                          {{ contextSummary.latest_coach_reply.content }}
                        </dd>
                      </div>
                      <div v-if="contextSummary.latest_coach_reply.created_at" class="overview-kv-row">
                        <dt class="overview-kv-label">时间</dt>
                        <dd class="overview-kv-value">
                          {{ formatDateTime(contextSummary.latest_coach_reply.created_at) }}
                        </dd>
                      </div>
                    </dl>
                    <p v-else class="empty-hint">暂无最近教练反馈</p>
                  </section>
                </div>

                <section
                  v-if="contextSummary.stage_training_content.length > 0"
                  class="overview-panel cdv-glass"
                >
                  <h3 class="overview-panel-title">当前阶段训练内容参考</h3>
                  <div class="context-stage-content-list">
                    <div
                      v-for="(item, idx) in contextSummary.stage_training_content"
                      :key="`stage-content-${idx}`"
                      class="context-stage-content-item"
                    >
                      <p class="context-stage-content-title">{{ item.title }}</p>
                      <p v-if="item.stage" class="context-stage-content-meta">
                        阶段：{{ formatContextStageLabel(item.stage) }}
                      </p>
                      <p v-if="item.content" class="context-stage-content-text">
                        {{ item.content }}
                      </p>
                    </div>
                  </div>
                </section>

                <section
                  v-if="contextSummary.missing_fields.length > 0"
                  class="overview-panel cdv-glass overview-panel--muted"
                >
                  <h3 class="overview-panel-title">缺失信息</h3>
                  <ul class="overview-text-list overview-text-list--muted">
                    <li
                      v-for="(field, idx) in contextSummary.missing_fields"
                      :key="`missing-${idx}`"
                    >
                      缺少{{ formatMissingFieldLabel(field) }}
                    </li>
                  </ul>
                </section>
              </div>

              <div class="overview-grid">
                <div class="overview-card cdv-glass">
                  <h3 class="card-title">最近打卡</h3>
                  <div v-if="userData.recentCheckin" class="checkin-info">
                    <p>{{ formatDate(userData.recentCheckin.checkinDate) }}</p>
                    <p>疼痛评分: <PainScoreBadge :score="userData.recentCheckin.painScore" /></p>
                    <p v-if="userData.recentCheckin.note">备注: {{ userData.recentCheckin.note }}</p>
                  </div>
                  <p v-else class="empty-hint">暂无打卡记录</p>
                </div>

                <div class="overview-card cdv-glass">
                  <h3 class="card-title">最近日志</h3>
                  <div v-if="userData.recentLog" class="log-info">
                    <p>{{ formatDate(userData.recentLog.logDate) }}</p>
                    <p><CompletionTag :status="userData.recentLog.completionStatus" /></p>
                    <p>疼痛: <PainScoreBadge :score="userData.recentLog.painScore" /></p>
                  </div>
                  <p v-else class="empty-hint">暂无训练日志</p>
                </div>

                <div class="overview-card cdv-glass">
                  <h3 class="card-title">待处理工单</h3>
                  <div v-if="userData.pendingTickets.length > 0" class="tickets-list">
                    <div
                      v-for="ticket in userData.pendingTickets.slice(0, 3)"
                      :key="ticket.id"
                      class="ticket-item"
                    >
                      <span class="ticket-title">{{ ticket.title }}</span>
                      <RiskBadge :level="ticket.riskLevel" />
                    </div>
                  </div>
                  <p v-else class="empty-hint">暂无待处理工单</p>
                </div>
              </div>
            </template>

            <TrainingDeliveryPanel
              v-else-if="activeTab === 'delivery'"
              :key="Number(route.params.id)"
              :learner-id="Number(route.params.id)"
            />

            <!-- Assessment Tab -->
            <template v-else-if="activeTab === 'assessment'">
              <div
                v-if="userData.assessments && userData.assessments.length > 0"
                class="logs-list"
              >
                <div
                  v-for="assessment in userData.assessments"
                  :key="assessment.id"
                  class="assessment-detail cdv-glass"
                >
                  <h3 class="card-title">自测建档记录</h3>
                  <div class="detail-grid">
                    <div class="detail-item">
                      <span class="detail-label">自测日期</span>
                      <span class="detail-value">{{
                        formatDate(assessment.createdAt || assessment.injuryDate)
                      }}</span>
                    </div>
                    <div class="detail-item">
                      <span class="detail-label">疼痛评分</span>
                      <PainScoreBadge
                        :score="assessment.currentPainScore ?? assessment.score ?? 0"
                      />
                    </div>
                    <div class="detail-item">
                      <span class="detail-label">推荐阶段</span>
                      <StageTag :stage="assessment.recommendedStage" />
                    </div>
                    <div class="detail-item">
                      <span class="detail-label">风险等级</span>
                      <RiskBadge :level="assessment.riskLevel" />
                    </div>
                    <div v-if="assessment.resultSummary" class="detail-item detail-item-full">
                      <span class="detail-label">结果摘要</span>
                      <p class="detail-value detail-value-block summary-inline">
                        <template
                          v-for="(row, rowIdx) in parseResultSummaryFields(
                            assessment.resultSummary
                          )"
                          :key="rowIdx"
                        >
                          <span v-if="rowIdx > 0" class="summary-inline-sep">；</span>
                          <span class="summary-inline-label">{{ row.label }}：</span>
                          <span class="summary-inline-val">{{
                            formatSummaryValue(row)
                          }}</span>
                        </template>
                      </p>
                    </div>
                  </div>
                </div>
              </div>
              <EmptyState
                v-else
                title="暂无自测记录"
                description="该学员尚未完成自测建档"
              />
            </template>

            <!-- Checkins Tab -->
            <template v-else-if="activeTab === 'checkins'">
              <div class="checkins-section">
                <CalendarView
                  :checkins="userData.checkins"
                  :readonly="true"
                />
                <div class="checkins-list cdv-glass">
                  <h3 class="card-title">打卡记录</h3>
                  <div v-if="userData.checkins.length > 0" class="list-body">
                    <div
                      v-for="checkin in userData.checkins"
                      :key="checkin.id"
                      class="checkin-row"
                    >
                      <span class="checkin-date">{{ formatDate(checkin.checkinDate) }}</span>
                      <PainScoreBadge :score="checkin.painScore" />
                      <span v-if="checkin.note" class="checkin-note">{{ checkin.note }}</span>
                    </div>
                  </div>
                  <p v-else class="empty-hint">暂无打卡记录</p>
                </div>
              </div>
            </template>

            <!-- Logs Tab -->
            <template v-else-if="activeTab === 'logs'">
              <div v-if="userData.logs.length > 0" class="logs-list">
                <div
                  v-for="log in userData.logs"
                  :key="log.id"
                  class="log-card cdv-glass"
                >
                  <div class="log-header">
                    <span class="log-date">{{ formatDate(log.logDate) }}</span>
                    <StageTag :stage="log.stage" />
                  </div>
                  <p class="log-content">{{ log.content }}</p>
                  <div class="training-log-meta">
                    <span
                      class="training-log-pill"
                      :class="completionPillClass(log.completionStatus)"
                    >
                      <span class="training-log-pill-label">完成</span>
                      <span class="training-log-pill-value">{{
                        completionLabels[log.completionStatus] || log.completionStatus
                      }}</span>
                    </span>
                    <span class="training-log-pill" :class="painPillClass(log.painScore)">
                      <span class="training-log-pill-label">疼痛</span>
                      <span class="training-log-pill-value">{{ log.painScore }}</span>
                    </span>
                    <span class="training-log-pill" :class="getSwellingPillClass(log.swellingChange)">
                      <span class="training-log-pill-label">肿胀</span>
                      <span class="training-log-pill-value">{{
                        swellingLabels[log.swellingChange] || log.swellingChange
                      }}</span>
                    </span>
                    <span
                      class="training-log-pill"
                      :class="getInstabilityPillClass(log.instabilityStatus)"
                    >
                      <span class="training-log-pill-label">不稳</span>
                      <span class="training-log-pill-value">{{
                        instabilityLabels[log.instabilityStatus] || log.instabilityStatus
                      }}</span>
                    </span>
                  </div>
                </div>
              </div>
              <EmptyState
                v-else
                title="暂无训练日志"
                description="该学员尚未提交训练日志"
              />
            </template>

            <!-- Chat Tab -->
            <template v-else-if="activeTab === 'chat'">
              <div v-if="retrievalLogsLoading" class="qa-logs-status cdv-glass">
                <p class="qa-logs-status-text">正在加载 AI 问答记录…</p>
              </div>
              <div v-else-if="retrievalLogsError" class="qa-logs-status cdv-glass is-error">
                <p class="qa-logs-status-text">AI 问答记录加载失败，请稍后重试</p>
              </div>
              <div v-else-if="retrievalLogs.length > 0" class="qa-logs-list">
                <div
                  v-for="(record, index) in retrievalLogs"
                  :key="`${record.created_at}-${index}`"
                  class="qa-log-card cdv-glass"
                >
                  <div class="qa-log-header">
                    <span class="qa-log-time">{{ formatDateTime(record.created_at) }}</span>
                    <RiskBadge
                      v-if="record.risk_level"
                      :level="mapRiskLevel(record.risk_level)"
                    />
                  </div>
                  <div class="qa-log-field">
                    <span class="qa-log-label">问题</span>
                    <p class="qa-log-value">{{ record.query }}</p>
                  </div>
                  <div class="qa-log-field">
                    <span class="qa-log-label">回答摘要</span>
                    <p class="qa-log-value qa-log-answer">{{ record.answer_summary || '—' }}</p>
                  </div>
                  <div class="qa-log-meta">
                    <span class="training-log-pill is-neutral">
                      <span class="training-log-pill-label">回答类型</span>
                      <span class="training-log-pill-value">{{
                        formatAnswerType(record.final_answer_type)
                      }}</span>
                    </span>
                    <span class="training-log-pill is-neutral">
                      <span class="training-log-pill-label">检索方式</span>
                      <span class="training-log-pill-value">{{
                        formatRetrievalMethod(record.retrieval_method)
                      }}</span>
                    </span>
                    <span class="training-log-pill is-neutral">
                      <span class="training-log-pill-label">意图</span>
                      <span class="training-log-pill-value">{{ formatIntent(record.intent) }}</span>
                    </span>
                    <span class="training-log-pill is-neutral">
                      <span class="training-log-pill-label">风险</span>
                      <span class="training-log-pill-value">{{
                        formatRiskLevelLabel(record.risk_level)
                      }}</span>
                    </span>
                    <span
                      v-if="record.similarity_score != null"
                      class="training-log-pill is-neutral"
                    >
                      <span class="training-log-pill-label">相似度</span>
                      <span class="training-log-pill-value">{{
                        formatSimilarityScore(record.similarity_score)
                      }}</span>
                    </span>
                  </div>
                  <div
                    v-if="record.source_summaries && record.source_summaries.length > 0"
                    class="qa-log-sources"
                  >
                    <span class="qa-log-label">来源摘要</span>
                    <ul class="qa-log-source-list">
                      <li
                        v-for="(source, sourceIndex) in record.source_summaries"
                        :key="`${record.created_at}-src-${sourceIndex}`"
                      >
                        {{ formatSourceSummary(source) }}
                      </li>
                    </ul>
                  </div>
                  <div v-if="record.has_ticket" class="qa-log-ticket">
                    <span class="qa-log-ticket-badge">已生成风险工单</span>
                    <span
                      v-if="record.ticket_status"
                      class="qa-log-ticket-status"
                    >{{ formatTicketStatusLabel(record.ticket_status) }}</span>
                  </div>
                </div>
              </div>
              <EmptyState
                v-else
                title="暂无 AI 问答记录"
                description="该学员尚未使用 AI 问答"
              />
            </template>

            <!-- Tickets Tab -->
            <template v-else-if="activeTab === 'tickets'">
              <div v-if="userData.tickets.length > 0" class="tickets-list-full">
                <div
                  v-for="ticket in userData.tickets"
                  :key="ticket.id"
                  class="ticket-card cdv-glass"
                >
                  <div class="ticket-header">
                    <span class="ticket-title">{{ ticket.title }}</span>
                    <TicketStatusTag :status="ticket.status" />
                  </div>
                  <p class="ticket-desc">{{ ticket.description || '无描述' }}</p>
                  <div class="ticket-footer">
                    <RiskBadge :level="ticket.riskLevel" />
                    <span class="ticket-date">{{ formatDate(ticket.createdAt) }}</span>
                  </div>
                </div>
              </div>
              <EmptyState
                v-else
                title="暂无工单"
                description="该学员暂无工单记录"
              />
            </template>

            <!-- Videos Tab -->
            <template v-else-if="activeTab === 'videos'">
              <EmptyState
                title="暂无视频"
                description="该学员尚未上传训练视频"
              />
            </template>

            <!-- Notes Tab -->
            <template v-else-if="activeTab === 'notes'">
              <div class="notes-section cdv-glass">
                <h3 class="card-title">教练备注</h3>
                <textarea
                  class="notes-textarea"
                  placeholder="添加关于该学员的备注..."
                  rows="6"
                ></textarea>
                <button class="btn btn-primary mt-md">保存备注</button>
              </div>
            </template>
          </div>
        </template>

        <EmptyState
          v-else
          title="学员不存在"
          description="该学员可能已被删除"
        />
        </template>
    </div>
  </div>
</template>

<style scoped>
.cdv-page {
  width: 100%;
  display: flex;
  justify-content: center;
  box-sizing: border-box;
  overflow: visible;
  font-family: inherit;
}

.cdv-inner {
  width: min(1560px, calc(100% - 64px));
  max-width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
  overflow: visible;
}

.back-btn {
  display: inline-flex;
  align-items: center;
  padding: 8px 0;
  margin-bottom: 16px;
  font-size: 14px;
  font-family: inherit;
  color: #7dd3fc;
  background: none;
  border: none;
  cursor: pointer;
  transition: color 0.15s ease;
}

.back-btn:hover {
  color: #bae6fd;
}

.cdv-glass {
  background: rgba(15, 23, 42, 0.68);
  border: 1px solid rgba(125, 211, 252, 0.14);
  border-radius: 24px;
  box-shadow: 0 8px 32px -8px rgba(0, 0, 0, 0.45);
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
}

.user-header {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 24px;
  padding: 24px 28px;
}

.cdv-avatar {
  width: 80px;
  height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 700;
  color: #c7d2fe;
  background: linear-gradient(145deg, rgba(56, 189, 248, 0.22), rgba(99, 102, 241, 0.28));
  border: 1px solid rgba(125, 211, 252, 0.28);
  border-radius: 50%;
  flex-shrink: 0;
}

.user-info {
  flex: 1;
  min-width: 0;
}

.user-name {
  font-size: 24px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0 0 8px;
  font-family: inherit;
}

.user-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.meta-text {
  font-size: 14px;
  color: #94a3b8;
}

.user-stats {
  display: flex;
  gap: 12px;
  flex-shrink: 0;
}

.stat {
  min-width: 88px;
  padding: 12px 16px;
  text-align: center;
  background: rgba(7, 20, 47, 0.72);
  border: 1px solid rgba(125, 211, 252, 0.12);
  border-radius: 16px;
}

.stat-value {
  display: block;
  font-size: 24px;
  font-weight: 800;
  color: #7dd3fc;
  line-height: 1.1;
}

.stat-label {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: #94a3b8;
}

.tabs {
  display: flex;
  gap: 4px;
  padding: 6px;
  margin-bottom: 24px;
  background: rgba(15, 23, 42, 0.58);
  border: 1px solid rgba(125, 211, 252, 0.14);
  border-radius: 16px;
  overflow-x: auto;
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
}

.tab {
  padding: 10px 16px;
  font-size: 14px;
  font-family: inherit;
  border: 1px solid transparent;
  border-radius: 12px;
  white-space: nowrap;
  color: #94a3b8;
  background: transparent;
  cursor: pointer;
  transition:
    color 0.15s ease,
    background 0.15s ease,
    border-color 0.15s ease;
}

.tab:hover {
  color: #e2e8f0;
  background: rgba(56, 189, 248, 0.08);
}

.tab.active {
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.2);
  border-color: rgba(56, 189, 248, 0.35);
}

.tab-content {
  min-height: 400px;
}

.overview-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-top: 16px;
}

.overview-layout {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.overview-panel {
  padding: 18px 20px;
  border: 1px solid rgba(148, 163, 184, 0.14);
  background: rgba(7, 20, 47, 0.42);
}

.overview-panel.is-error .empty-hint {
  color: #fca5a5;
}

.overview-panel--muted {
  background: rgba(7, 20, 47, 0.28);
}

.overview-panel-title {
  margin: 0 0 14px;
  font-size: 15px;
  font-weight: 700;
  color: #e2e8f0;
  letter-spacing: 0.02em;
}

.overview-panel-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.overview-kv-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 16px;
}

.overview-kv-grid--metrics {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.overview-kv-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.overview-kv-item--wide {
  grid-column: 1 / -1;
}

.overview-kv-list {
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.overview-kv-row {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 10px;
  align-items: start;
}

.overview-kv-label {
  margin: 0;
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
  line-height: 1.45;
}

.overview-kv-value {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: #e2e8f0;
  line-height: 1.5;
}

.overview-kv-value--accent {
  color: #7dd3fc;
}

.overview-kv-value--block {
  font-weight: 500;
  color: #cbd5e1;
  white-space: pre-wrap;
}

.overview-body-text,
.overview-text-list {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
  color: #cbd5e1;
}

.overview-text-list {
  padding-left: 18px;
}

.overview-text-list li {
  margin-bottom: 6px;
}

.overview-text-list--muted {
  color: #94a3b8;
}

.context-summary-card {
  padding: 20px 24px;
  margin-bottom: 16px;
}

.context-summary-status.is-error .empty-hint {
  color: #fca5a5;
}

.context-summary-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.context-summary-top {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}

.context-summary-top-wide {
  grid-column: 1 / -1;
}

.context-summary-section {
  padding-top: 4px;
}

.context-section-title {
  margin: 0 0 8px;
  font-size: 13px;
  font-weight: 600;
  color: #94a3b8;
}

.context-summary-list {
  margin: 0;
  padding-left: 18px;
  color: #e2e8f0;
  font-size: 14px;
  line-height: 1.55;
}

.context-summary-list li {
  margin-bottom: 4px;
}

.context-plan-hint {
  margin: 0;
  font-size: 14px;
  color: #cbd5e1;
  line-height: 1.55;
}

.context-detail-block p {
  margin: 0 0 6px;
  font-size: 14px;
  color: #e2e8f0;
  line-height: 1.5;
}

.context-stage-content-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.context-stage-content-item {
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.12);
}

.context-stage-content-title {
  margin: 0 0 4px;
  font-size: 14px;
  font-weight: 600;
  color: #e2e8f0;
}

.context-stage-content-meta,
.context-stage-content-text {
  margin: 0;
  font-size: 13px;
  color: #94a3b8;
  line-height: 1.5;
}

.context-missing-list {
  color: #94a3b8;
}

@media (max-width: 900px) {
  .overview-panel-grid,
  .overview-kv-grid--metrics {
    grid-template-columns: 1fr;
  }

  .overview-kv-row {
    grid-template-columns: 1fr;
    gap: 4px;
  }

  .context-summary-top {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 1024px) {
  .overview-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 640px) {
  .overview-grid {
    grid-template-columns: 1fr;
  }
}

.overview-card,
.assessment-detail,
.checkins-list,
.log-card,
.chat-history,
.ticket-card,
.notes-section {
  padding: 20px 24px;
}

.overview-card {
  min-height: 150px;
}

.card-title {
  font-size: 14px;
  font-weight: 600;
  color: #94a3b8;
  margin: 0 0 12px;
  font-family: inherit;
}

.empty-hint {
  color: #64748b;
  font-size: 14px;
}

.checkin-info p,
.log-info p {
  margin: 0 0 8px;
  font-size: 14px;
  color: #e2e8f0;
}

.tickets-list .ticket-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}

.tickets-list .ticket-item:last-child {
  border-bottom: none;
}

.ticket-title {
  font-size: 14px;
  color: #e2e8f0;
}

.detail-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.detail-label {
  font-size: 12px;
  color: #94a3b8;
}

.detail-value {
  font-size: 14px;
  font-weight: 500;
  color: #e2e8f0;
}

.detail-item-full {
  grid-column: 1 / -1;
}

.detail-value-block {
  font-weight: 400;
  line-height: 1.5;
  white-space: pre-wrap;
  color: #cbd5e1;
}

.summary-inline {
  margin: 0;
}

.summary-inline-label,
.summary-inline-sep {
  color: rgba(148, 163, 184, 0.78);
}

.summary-inline-val {
  color: rgba(226, 232, 240, 0.96);
  font-weight: 500;
}

.checkins-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

@media (max-width: 1024px) {
  .checkins-section {
    grid-template-columns: 1fr;
  }
}

.list-body {
  overflow: visible;
}

.checkin-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}

.checkin-row:last-child {
  border-bottom: none;
}

.checkin-date {
  font-size: 14px;
  font-weight: 500;
  min-width: 100px;
  color: #e2e8f0;
}

.checkin-note {
  font-size: 12px;
  color: #94a3b8;
  flex: 1;
}

.logs-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.log-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.log-date {
  font-size: 16px;
  font-weight: 600;
  color: #f1f5f9;
}

.log-content {
  font-size: 14px;
  line-height: 1.6;
  color: #cbd5e1;
  margin-bottom: 12px;
}

.training-log-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 12px;
  margin-top: 4px;
}

.training-log-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 32px;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(125, 211, 252, 0.16);
  font-size: 13px;
  line-height: 1.2;
  white-space: nowrap;
}

.training-log-pill-label {
  color: #94a3b8;
  font-weight: 500;
}

.training-log-pill-value {
  color: #e0f2fe;
  font-weight: 700;
}

.training-log-pill.is-success {
  background: rgba(16, 185, 129, 0.14);
  border-color: rgba(52, 211, 153, 0.26);
}

.training-log-pill.is-success .training-log-pill-value {
  color: #6ee7b7;
}

.training-log-pill.is-warn {
  background: rgba(245, 158, 11, 0.12);
  border-color: rgba(251, 191, 36, 0.28);
}

.training-log-pill.is-warn .training-log-pill-value {
  color: #fcd34d;
}

.training-log-pill.is-danger {
  background: rgba(239, 68, 68, 0.12);
  border-color: rgba(248, 113, 113, 0.28);
}

.training-log-pill.is-danger .training-log-pill-value {
  color: #fca5a5;
}

.training-log-pill.is-neutral {
  background: rgba(15, 23, 42, 0.72);
  border-color: rgba(125, 211, 252, 0.16);
}

.training-log-pill.is-neutral .training-log-pill-value {
  color: #bae6fd;
}

.training-log-pill.is-pain-low {
  background: rgba(56, 189, 248, 0.1);
  border-color: rgba(125, 211, 252, 0.22);
}

.training-log-pill.is-pain-low .training-log-pill-value {
  color: #7dd3fc;
}

.training-log-pill.is-pain-mid {
  background: rgba(245, 158, 11, 0.14);
  border-color: rgba(251, 191, 36, 0.3);
}

.training-log-pill.is-pain-mid .training-log-pill-value {
  color: #fbbf24;
}

.training-log-pill.is-pain-high {
  background: rgba(239, 68, 68, 0.14);
  border-color: rgba(248, 113, 113, 0.32);
}

.training-log-pill.is-pain-high .training-log-pill-value {
  color: #f87171;
}

.chat-history {
  overflow: visible;
}

.qa-logs-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.qa-log-card {
  padding: 20px 24px;
}

.qa-log-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.qa-log-time {
  font-size: 12px;
  color: #64748b;
}

.qa-log-field {
  margin-bottom: 12px;
}

.qa-log-label {
  display: block;
  font-size: 12px;
  color: #94a3b8;
  margin-bottom: 4px;
}

.qa-log-value {
  margin: 0;
  font-size: 14px;
  color: #e2e8f0;
  line-height: 1.55;
  white-space: pre-wrap;
}

.qa-log-answer {
  color: #cbd5e1;
}

.qa-log-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}

.qa-log-sources {
  margin-bottom: 12px;
}

.qa-log-source-list {
  margin: 6px 0 0;
  padding-left: 18px;
  color: #cbd5e1;
  font-size: 13px;
  line-height: 1.5;
}

.qa-log-source-list li {
  margin-bottom: 4px;
}

.qa-log-ticket {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.qa-log-ticket-badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #fca5a5;
  background: rgba(239, 68, 68, 0.14);
  border: 1px solid rgba(248, 113, 113, 0.28);
}

.qa-log-ticket-status {
  font-size: 12px;
  color: #94a3b8;
}

.qa-logs-status {
  padding: 24px;
  text-align: center;
}

.qa-logs-status.is-error .qa-logs-status-text {
  color: #fca5a5;
}

.qa-logs-status-text {
  margin: 0;
  font-size: 14px;
  color: #94a3b8;
}

.messages-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.message {
  max-width: 70%;
  padding: 12px 16px;
  border-radius: 14px;
  font-size: 14px;
}

.message.user {
  margin-left: auto;
  background: rgba(56, 189, 248, 0.18);
  border: 1px solid rgba(56, 189, 248, 0.22);
  color: #e2e8f0;
}

.message.assistant {
  margin-right: auto;
  background: rgba(7, 20, 47, 0.85);
  border: 1px solid rgba(148, 163, 184, 0.14);
  color: #cbd5e1;
}

.message-content {
  margin-bottom: 4px;
}

.message-time {
  font-size: 11px;
  color: #64748b;
  text-align: right;
}

.tickets-list-full {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ticket-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.ticket-desc {
  font-size: 14px;
  color: #94a3b8;
  margin-bottom: 12px;
}

.ticket-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.ticket-date {
  font-size: 12px;
  color: #64748b;
}

.notes-section {
  max-width: none;
}

.notes-textarea {
  width: 100%;
  padding: 12px 14px;
  font-size: 14px;
  font-family: inherit;
  color: #e2e8f0;
  background: rgba(7, 20, 47, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 14px;
  resize: vertical;
}

.notes-textarea::placeholder {
  color: #64748b;
}

.notes-textarea:focus {
  outline: none;
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}

.coach-detail-loading-soft {
  min-height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(203, 213, 225, 0.62);
  font-size: 14px;
  letter-spacing: 0.08em;
}

.cdv-inner :deep(.btn-primary) {
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.22);
  border: 1px solid rgba(56, 189, 248, 0.4);
}

.cdv-inner :deep(.btn-primary:hover:not(:disabled)) {
  background: rgba(56, 189, 248, 0.32);
}

@media (max-width: 768px) {
  .cdv-inner {
    width: min(1560px, calc(100% - 32px));
  }

  .user-header {
    flex-direction: column;
    text-align: center;
  }

  .user-meta {
    justify-content: center;
  }

  .user-stats {
    width: 100%;
    justify-content: center;
    flex-wrap: wrap;
  }

  .detail-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
