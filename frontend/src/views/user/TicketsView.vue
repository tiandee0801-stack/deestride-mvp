<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import TicketStatusTag from '@/components/common/TicketStatusTag.vue'
import {
  getOwnRiskTicket,
  getOwnRiskTickets,
  type RiskTicketDetail,
  type RiskTicketSummary
} from '@/api/riskTickets'
import { mapTicketUiStatus } from '@/utils/ticketStatus'

const route = useRoute()
const loading = ref(true)
const error = ref('')
const tickets = ref<RiskTicketSummary[]>([])
const statusFilter = ref('all')
const expandedTicketId = ref<number | null>(null)
const expandedTicket = ref<RiskTicketDetail | null>(null)
const detailLoading = ref(false)
const detailError = ref('')
let detailRequest = 0

const statusOptions = [
  { value: 'all', label: '全部' },
  { value: 'open', label: '待处理' },
  { value: 'processing', label: '处理中' },
  { value: 'replied', label: '已回复' },
  { value: 'closed', label: '已关闭' }
]

const filteredTickets = computed(() => {
  if (statusFilter.value === 'all') return tickets.value
  return tickets.value.filter(ticket => ticket.status === statusFilter.value)
})
const linkedTicketError = computed(() =>
  detailError.value && !tickets.value.some(ticket => ticket.id === expandedTicketId.value)
)

const triggerLabels: Record<string, string> = {
  assessment: '自测建档',
  checkin: '每日打卡',
  training_log: '训练日志',
  message: 'AI 问答',
  manual: '人工登记'
}

function riskLevel(value: string) {
  if (value === 'high' || value === 'emergency') return 'high'
  if (value === 'medium') return 'medium'
  return 'low'
}

async function loadTickets() {
  loading.value = true
  error.value = ''
  try {
    tickets.value = await getOwnRiskTickets()
    await openLinkedTicket()
  } catch {
    error.value = '工单列表暂时无法加载，请重试。'
  } finally {
    loading.value = false
  }
}

async function openLinkedTicket() {
  const id = Number(route.query.ticket)
  if (Number.isSafeInteger(id) && id > 0) {
    statusFilter.value = 'all'
    await openTicket(id)
  }
}

async function openTicket(id: number) {
  const request = ++detailRequest
  expandedTicketId.value = id
  expandedTicket.value = null
  detailError.value = ''
  detailLoading.value = true
  try {
    const detail = await getOwnRiskTicket(id)
    if (request !== detailRequest) return
    expandedTicket.value = detail
    tickets.value = tickets.value.map(item => item.id === id ? detail : item)
  } catch {
    if (request === detailRequest) {
      detailError.value = '工单详情暂时无法读取，或你已无权访问此工单。'
    }
  } finally {
    if (request === detailRequest) detailLoading.value = false
  }
}

function toggleTicket(id: number) {
  if (expandedTicketId.value === id) {
    detailRequest++
    expandedTicketId.value = null
    expandedTicket.value = null
    detailLoading.value = false
    return
  }
  void openTicket(id)
}

onMounted(loadTickets)
watch(() => route.query.ticket, openLinkedTicket)

function formatDate(dateStr: string) {
  const date = new Date(dateStr)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString('zh-CN')
}
</script>

<template>
  <div class="tickets-page">
    <main class="page-content">
      <div class="page-header">
        <h1 class="page-title">我的工单</h1>
        <select v-model="statusFilter" class="status-filter" aria-label="按状态筛选工单">
          <option v-for="opt in statusOptions" :key="opt.value" :value="opt.value">
            {{ opt.label }}
          </option>
        </select>
      </div>

      <p v-if="linkedTicketError" role="alert">{{ detailError }}</p>
      <LoadingSkeleton v-if="loading" type="list" :lines="3" />
      <div v-else-if="error" role="alert">
        <p>{{ error }}</p>
        <button class="btn btn-secondary" type="button" @click="loadTickets">重新加载</button>
      </div>
      <div v-else-if="filteredTickets.length" class="tickets-list">
        <div
          v-for="ticket in filteredTickets"
          :key="ticket.id"
          class="ticket-item"
          :class="{ expanded: expandedTicketId === ticket.id }"
        >
          <button
            class="ticket-summary"
            type="button"
            :aria-expanded="expandedTicketId === ticket.id"
            @click="toggleTicket(ticket.id)"
          >
            <span class="ticket-header">
              <span class="ticket-title">{{ ticket.title }}</span>
              <TicketStatusTag :status="mapTicketUiStatus(ticket.status)" />
            </span>
            <span class="ticket-meta">
              <span>来源：{{ triggerLabels[ticket.source_type] || '其他' }}</span>
              <time :datetime="ticket.created_at">{{ formatDate(ticket.created_at) }}</time>
            </span>
            <span class="ticket-footer">
              <RiskBadge :level="riskLevel(ticket.risk_level)" />
            </span>
          </button>

          <div v-if="expandedTicketId === ticket.id" class="ticket-detail">
            <LoadingSkeleton v-if="detailLoading" type="list" :lines="2" />
            <div v-else-if="detailError" role="alert">
              <p>{{ detailError }}</p>
              <button class="btn btn-secondary" type="button" @click="openTicket(ticket.id)">重新加载详情</button>
            </div>
            <template v-else-if="expandedTicket">
              <div v-if="expandedTicket.description" class="detail-section">
                <h2 class="detail-label">{{ expandedTicket.source_type === 'message' ? '原提问' : '工单说明' }}</h2>
                <p class="detail-content">{{ expandedTicket.description }}</p>
              </div>
              <div class="detail-section">
                <h2 class="detail-label">教练回复</h2>
                <div v-for="reply in expandedTicket.replies" :key="reply.id" class="ticket-reply">
                  <p class="detail-label">
                    {{ reply.coach_name || '教练' }} · {{ formatDate(reply.created_at) }}
                  </p>
                  <p class="detail-content">{{ reply.content }}</p>
                </div>
                <p v-if="!expandedTicket.replies.length" class="detail-content">暂无回复。</p>
              </div>
            </template>
          </div>
        </div>
      </div>
      <EmptyState v-else :title="statusFilter === 'all' ? '暂无工单' : '该状态下暂无工单'" />
    </main>
  </div>
</template>

<style scoped>
.tickets-page {
  width: 100%;
}

.page-content {
  max-width: 800px;
  margin: 0 auto;
  padding: var(--spacing-32) var(--spacing-24);
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 0;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
}

.status-filter {
  padding: 8px 12px;
  font-size: 14px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background-color: var(--color-bg-card);
  color: var(--color-text-primary);
}

.tickets-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ticket-item {
  background-color: var(--color-bg-card);
  border-radius: 8px;
  box-shadow: var(--shadow-sm);
  overflow: hidden;
  transition: all 0.2s ease;
}

.ticket-item.expanded {
  box-shadow: var(--shadow-md);
}

.ticket-summary {
  display: block;
  width: 100%;
  padding: 16px;
  border: 0;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.ticket-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.ticket-title {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-primary);
  flex: 1;
}

.ticket-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-bottom: 8px;
}

.ticket-footer {
  display: flex;
  justify-content: flex-end;
}

.ticket-detail {
  padding: 0 16px 16px;
  border-top: 1px solid var(--color-border);
  margin-top: 0;
  padding-top: 16px;
}

.detail-section {
  margin-bottom: 16px;
}

.detail-label {
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-bottom: 4px;
}

.detail-content {
  font-size: 14px;
  color: var(--color-text-primary);
  line-height: 1.6;
}

.ticket-reply + .ticket-reply {
  margin-top: 12px;
}

.detail-content {
  white-space: pre-wrap;
}
</style>
