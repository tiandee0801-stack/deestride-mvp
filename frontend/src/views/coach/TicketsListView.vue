<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import TicketStatusTag from '@/components/common/TicketStatusTag.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import CoachDarkSelect from '@/components/common/CoachDarkSelect.vue'
import { getRiskTickets } from '@/api/admin'
import type { Ticket } from '@/api/types'
import { resolveLearnerDisplayName } from '@/utils/authUser'
import {
  countPendingTickets,
  isTicketActionable,
  mapTicketUiStatus,
  matchesTicketStatusFilter
} from '@/utils/ticketStatus'

type TicketListItem = Ticket & { userName: string }

const LOADING_DELAY_MS = 300

const router = useRouter()
const loading = ref(true)
const showLoading = ref(false)
let loadingTimer: ReturnType<typeof setTimeout> | undefined

const tickets = ref<TicketListItem[]>([])
const statusFilter = ref('pending')
const riskFilter = ref('all')
const ticketNavError = ref('')

const statusOptions = [
  { value: 'all', label: '全部状态' },
  { value: 'pending', label: '待处理' },
  { value: 'processing', label: '处理中' },
  { value: 'replied', label: '已回复' },
  { value: 'closed', label: '已关闭' }
]

const riskOptions = [
  { value: 'all', label: '全部风险' },
  { value: 'high', label: '高风险' },
  { value: 'medium', label: '中风险' },
  { value: 'low', label: '低风险' }
]

const triggerLabels: Record<string, string> = {
  assessment: '自测建档',
  checkin: '每日打卡',
  training_log: '训练日志',
  message: 'AI 问答',
  manual: '人工登记'
}

function mapRiskLevel(level: string): Ticket['riskLevel'] {
  if (level === 'high' || level === 'emergency') return 'high'
  if (level === 'medium') return 'medium'
  if (level === 'low' || level === 'normal') return 'low'
  return 'low'
}

function mapStatus(status: string): Ticket['status'] {
  return mapTicketUiStatus(status)
}

function mapTriggerType(sourceType: string): Ticket['triggerType'] {
  const allowed: Ticket['triggerType'][] = [
    'assessment',
    'checkin',
    'training_log',
    'message',
    'manual'
  ]
  if (allowed.includes(sourceType as Ticket['triggerType'])) {
    return sourceType as Ticket['triggerType']
  }
  return 'manual'
}

function parseTicketId(raw: unknown): number | null {
  const id = typeof raw === 'number' ? raw : Number(raw)
  if (!Number.isFinite(id) || id <= 0) return null
  return id
}

function mapBackendRiskTicket(row: Record<string, unknown>): TicketListItem {
  const userId = Number(row.user_id ?? 0)
  const ticketId = parseTicketId(row.id)
  const createdAt =
    typeof row.created_at === 'string'
      ? row.created_at
      : String(row.created_at ?? '')
  const updatedAt =
    typeof row.updated_at === 'string'
      ? row.updated_at
      : String(row.updated_at ?? '')

  return {
    id: ticketId ?? 0,
    userId,
    userName: resolveLearnerDisplayName(row, userId),
    title: String(row.title ?? ''),
    description: row.description != null ? String(row.description) : undefined,
    triggerType: mapTriggerType(String(row.source_type ?? 'manual')),
    triggerId: Number(row.source_id ?? 0),
    status: mapStatus(String(row.status ?? '')),
    riskLevel: mapRiskLevel(String(row.risk_level ?? '')),
    createdAt,
    updatedAt
  }
}

const filteredTickets = computed(() => {
  let result = tickets.value

  if (statusFilter.value !== 'all') {
    result = result.filter((t) =>
      matchesTicketStatusFilter(t.status, statusFilter.value)
    )
  }

  if (riskFilter.value !== 'all') {
    result = result.filter(t => t.riskLevel === riskFilter.value)
  }

  const riskOrder = { high: 0, medium: 1, low: 2 }
  return [...result].sort((a, b) => {
    const riskDiff = (riskOrder[a.riskLevel as keyof typeof riskOrder] || 2) -
                     (riskOrder[b.riskLevel as keyof typeof riskOrder] || 2)
    if (riskDiff !== 0) return riskDiff
    return new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
  })
})

const pendingCount = computed(() => countPendingTickets(tickets.value))

const highRiskCount = computed(() =>
  tickets.value.filter(
    (t) => t.riskLevel === 'high' && t.status !== 'closed'
  ).length
)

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
    const raw = await getRiskTickets()
    const list = Array.isArray(raw) ? raw : []
    tickets.value = list.map((row) =>
      mapBackendRiskTicket(row as Record<string, unknown>)
    )
  } catch (e) {
    console.error('[TicketsListView] getRiskTickets failed', e)
    tickets.value = []
  } finally {
    endLoading()
  }
})

onUnmounted(() => {
  if (loadingTimer) clearTimeout(loadingTimer)
})

function isTicketNavigable(id: number): boolean {
  return parseTicketId(id) != null
}

function goToTicket(id: number) {
  ticketNavError.value = ''
  const ticketId = parseTicketId(id)
  if (ticketId == null) {
    ticketNavError.value = '工单 ID 无效，无法打开详情'
    console.error('[TicketsListView] invalid ticket id', id)
    return
  }
  router.push({ name: 'coach-ticket-detail', params: { id: String(ticketId) } })
}

function formatDate(dateStr: string) {
  const date = new Date(dateStr)
  return `${date.getMonth() + 1}月${date.getDate()}日 ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}
</script>

<template>
  <div class="clp-page">
    <div class="clp-inner">
      <div class="clp-stats">
        <div class="clp-stat">
          <span class="clp-stat-value">{{ pendingCount }}</span>
          <span class="clp-stat-label">待处理</span>
        </div>
        <span class="clp-stat-divider" aria-hidden="true" />
        <div class="clp-stat clp-stat-danger">
          <span class="clp-stat-value">{{ highRiskCount }}</span>
          <span class="clp-stat-label">高风险</span>
        </div>
      </div>

      <div class="clp-filters">
        <CoachDarkSelect v-model="statusFilter" :options="statusOptions" />

        <CoachDarkSelect v-model="riskFilter" :options="riskOptions" />
      </div>

      <p v-if="ticketNavError" class="clp-nav-error" role="alert">{{ ticketNavError }}</p>

      <div v-if="showLoading" class="coach-loading-soft" aria-live="polite">
        加载中...
      </div>

      <template v-else-if="!loading">
        <div v-if="filteredTickets.length > 0" class="clp-table-panel">
          <table class="clp-table">
            <thead>
              <tr>
                <th>工单标题</th>
                <th>学员</th>
                <th>触发来源</th>
                <th>风险等级</th>
                <th>状态</th>
                <th>创建时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="ticket in filteredTickets"
                :key="ticket.id"
                :class="{ 'is-high-risk': ticket.riskLevel === 'high' && ticket.status !== 'closed' }"
                @click="goToTicket(ticket.id)"
              >
                <td>
                  <span class="clp-row-title">{{ ticket.title }}</span>
                </td>
                <td>
                  <span class="clp-row-text">{{ ticket.userName || '学员' }}</span>
                </td>
                <td>
                  <span class="clp-text-muted">{{ triggerLabels[ticket.triggerType] }}</span>
                </td>
                <td>
                  <RiskBadge :level="ticket.riskLevel" />
                </td>
                <td>
                  <TicketStatusTag :status="ticket.status" />
                </td>
                <td>
                  <span class="clp-text-muted">{{ formatDate(ticket.createdAt) }}</span>
                </td>
                <td>
                  <button
                    type="button"
                    class="clp-btn"
                    :class="isTicketActionable(ticket.status) ? 'clp-btn-primary' : 'clp-btn-ghost'"
                    :disabled="!isTicketNavigable(ticket.id)"
                    :title="!isTicketNavigable(ticket.id) ? '工单 ID 无效' : undefined"
                    @click.stop="goToTicket(ticket.id)"
                  >
                    {{ isTicketActionable(ticket.status) ? '处理' : '查看' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <EmptyState
          v-else
          title="暂无工单"
          description="当前筛选条件下没有工单"
        />
      </template>
    </div>
  </div>
</template>

<style scoped>
.clp-page {
  width: 100%;
  display: flex;
  justify-content: center;
  font-family: inherit;
  box-sizing: border-box;
}

.clp-inner {
  width: min(1320px, calc(100% - 96px));
  max-width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
}

.clp-stats {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 18px 24px;
  margin-bottom: 16px;
  background: rgba(15, 23, 42, 0.58);
  border: 1px solid rgba(148, 163, 184, 0.13);
  border-radius: 20px;
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
}

.clp-stat {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.clp-stat-value {
  font-size: 28px;
  font-weight: 800;
  color: #7dd3fc;
  line-height: 1;
}

.clp-stat-danger .clp-stat-value {
  color: #fda4af;
}

.clp-stat-label {
  font-size: 14px;
  color: #94a3b8;
}

.clp-stat-divider {
  width: 1px;
  height: 32px;
  background: rgba(148, 163, 184, 0.2);
  flex-shrink: 0;
}

.clp-filters {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.clp-select {
  padding: 10px 16px;
  font-size: 14px;
  font-family: inherit;
  color: #e2e8f0;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 12px;
  min-width: 120px;
  cursor: pointer;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.clp-select:focus {
  outline: none;
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}

.clp-select option {
  background: #0f172a;
  color: #e2e8f0;
}

.clp-table-panel {
  background: rgba(15, 23, 42, 0.58);
  border: 1px solid rgba(148, 163, 184, 0.13);
  border-radius: 24px;
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
  box-shadow: 0 8px 32px -8px rgba(0, 0, 0, 0.45);
  overflow: hidden;
}

.clp-table {
  width: 100%;
  border-collapse: collapse;
}

.clp-table thead {
  background: linear-gradient(
    180deg,
    rgba(8, 18, 43, 0.99) 0%,
    rgba(6, 15, 35, 0.99) 100%
  );
}

.clp-table th {
  padding: 14px 18px;
  text-align: left;
  font-size: 12px;
  font-weight: 600;
  color: #94a3b8;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  border-bottom: 1px solid rgba(125, 211, 252, 0.16);
}

.clp-table tbody tr {
  cursor: pointer;
  transition: background 0.15s ease;
}

.clp-table tbody tr:hover {
  background: rgba(148, 163, 184, 0.08);
}

.clp-table tbody tr.is-high-risk {
  background: rgba(251, 113, 133, 0.06);
  box-shadow: inset 3px 0 0 rgba(251, 113, 133, 0.55);
}

.clp-table tbody tr.is-high-risk:hover {
  background: rgba(251, 113, 133, 0.1);
}

.clp-table td {
  padding: 16px 18px;
  border-top: 1px solid rgba(148, 163, 184, 0.08);
  font-size: 14px;
}

.clp-row-title {
  font-weight: 600;
  color: #f1f5f9;
}

.clp-row-text {
  color: #e2e8f0;
}

.clp-text-muted {
  color: #94a3b8;
  font-size: 13px;
}

.clp-btn {
  font-family: inherit;
  cursor: pointer;
  border-radius: 10px;
  padding: 6px 14px;
  font-size: 12px;
  font-weight: 500;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.clp-btn-primary {
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.22);
  border: 1px solid rgba(56, 189, 248, 0.4);
}

.clp-btn-primary:hover {
  background: rgba(56, 189, 248, 0.32);
  border-color: rgba(125, 211, 252, 0.5);
}

.clp-btn-ghost {
  color: #94a3b8;
  background: rgba(148, 163, 184, 0.08);
  border: 1px solid rgba(148, 163, 184, 0.18);
}

.clp-btn-ghost:hover {
  color: #cbd5e1;
  background: rgba(148, 163, 184, 0.14);
}

.clp-page :deep(.empty-state) {
  padding: 48px 24px;
  background: rgba(15, 23, 42, 0.45);
  border: 1px solid rgba(148, 163, 184, 0.1);
  border-radius: 24px;
}

.clp-page :deep(.empty-title) {
  color: #e2e8f0;
}

.clp-page :deep(.empty-description) {
  color: #64748b;
}

.clp-nav-error {
  margin: 0 0 12px;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(248, 113, 113, 0.35);
  color: #fecaca;
  font-size: 14px;
}

.coach-loading-soft {
  min-height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(203, 213, 225, 0.62);
  font-size: 14px;
  letter-spacing: 0.08em;
}

@media (max-width: 1024px) {
  .clp-inner {
    width: min(1320px, calc(100% - 48px));
  }

  .clp-table-panel {
    overflow-x: auto;
  }

  .clp-table {
    min-width: 800px;
  }
}
</style>
