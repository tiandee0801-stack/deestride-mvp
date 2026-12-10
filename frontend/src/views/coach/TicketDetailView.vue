<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TicketStatusTag from '@/components/common/TicketStatusTag.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import StageTag from '@/components/common/StageTag.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import { getAdminUserDetail } from '@/api/admin'
import { decideCoachRiskTicket, getCoachRiskTicket, type RiskTicketReply } from '@/api/riskTickets'
import { resolveLearnerDisplayName } from '@/utils/authUser'
import { mapTicketUiStatus } from '@/utils/ticketStatus'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const refreshing = ref(false)
const submitting = ref(false)
const closing = ref(false)
const ticketData = ref<any>(null)
const loadError = ref('')
const submitNotice = ref('')
const submitError = ref('')
const refreshNotice = ref('')
const replyContent = ref('')
let detailRequest = 0

type TicketRiskLevel = 'high' | 'medium' | 'low'
type TicketStatus = 'pending' | 'processing' | 'replied' | 'closed'
type TicketTriggerType =
  | 'assessment'
  | 'checkin'
  | 'training_log'
  | 'message'
  | 'manual'
type StageValue = 'protect' | 'recover' | 'strengthen' | 'return'

const triggerLabels: Record<string, string> = {
  assessment: '自测建档',
  checkin: '每日打卡',
  training_log: '训练日志',
  message: 'AI 问答',
  manual: '人工登记'
}

function mapRiskLevel(level: string): TicketRiskLevel {
  if (level === 'high' || level === 'emergency') return 'high'
  if (level === 'medium') return 'medium'
  if (level === 'low' || level === 'normal') return 'low'
  return 'low'
}

function mapStatus(status: string): TicketStatus {
  return mapTicketUiStatus(status)
}

function mapTriggerType(sourceType: string): TicketTriggerType {
  const allowed: TicketTriggerType[] = [
    'assessment',
    'checkin',
    'training_log',
    'message',
    'manual'
  ]
  if (allowed.includes(sourceType as TicketTriggerType)) {
    return sourceType as TicketTriggerType
  }
  return 'manual'
}

function parseTicketId(raw: unknown): number | null {
  const id = typeof raw === 'number' ? raw : Number(raw)
  if (!Number.isFinite(id) || id <= 0) return null
  return id
}

function mapBackendRiskTicket(row: Record<string, unknown>) {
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
    updatedAt,
    triggerSnapshot: null
  }
}

function mapCurrentStage(raw: unknown): StageValue {
  const stageValues: StageValue[] = ['protect', 'recover', 'strengthen', 'return']
  const value = String(raw ?? '').trim()
  if (!value) return 'recover'
  const lower = value.toLowerCase()
  if (stageValues.includes(lower as StageValue)) {
    return lower as StageValue
  }
  if (value.includes('保护') || lower.includes('protect')) return 'protect'
  if (value.includes('恢复') || lower.includes('recover')) return 'recover'
  if (value.includes('强化') || lower.includes('strengthen')) return 'strengthen'
  if (value.includes('重返') || lower.includes('return')) return 'return'
  return 'recover'
}

function mapBackendUser(detail: unknown, userId: number) {
  const payload = detail as Record<string, unknown> | null | undefined
  const u =
    payload?.user != null
      ? (payload.user as Record<string, unknown>)
      : (payload as Record<string, unknown> | null | undefined)
  const id = Number(u?.id ?? userId)
  const username = resolveLearnerDisplayName(
    {
      display_user_name: u?.display_user_name,
      user_nickname: u?.nickname ?? u?.username ?? u?.name,
      user_phone: u?.phone,
      user_id: id
    },
    userId
  )

  return {
    id,
    username,
    currentStage: mapCurrentStage(u?.current_stage ?? u?.currentStage)
  }
}

function mapBackendReply(row: RiskTicketReply) {
  return {
    id: Number(row.id ?? 0),
    content: String(row.content ?? ''),
    coachName: String(row.coach_name ?? '教练'),
    createdAt:
      typeof row.created_at === 'string'
        ? row.created_at
        : String(row.created_at ?? '')
  }
}

function readApiStatus(error: unknown): number | null {
  if (error && typeof error === 'object' && 'response' in error) {
    const status = (error as { response?: { status?: number } }).response?.status
    return typeof status === 'number' ? status : null
  }
  return null
}

const emptyStateTitle = computed(() => {
  if (loadError.value) return loadError.value
  return '工单不存在'
})

const emptyStateDescription = computed(() => {
  if (
    loadError.value === '工单 ID 无效' ||
    loadError.value === '工单不存在' ||
    loadError.value === '工单详情缺少有效 ID'
  ) {
    return '该工单可能已被删除或 ID 无效'
  }
  if (loadError.value) return '请返回工单列表后重试'
  return '该工单可能已被删除或 ID 无效'
})

async function loadTicketDetail() {
  const id = parseTicketId(route.params.id)
  const request = ++detailRequest
  const isRefresh = ticketData.value != null

  if (!isRefresh) {
    loadError.value = ''
    submitNotice.value = ''
    refreshNotice.value = ''
    ticketData.value = null
  }

  if (id == null) {
    ticketData.value = null
    loadError.value = '工单 ID 无效'
    return
  }

  try {
    const row = await getCoachRiskTicket(id)
    const rowId = parseTicketId(row.id)
    if (rowId == null) {
      if (!isRefresh) {
        ticketData.value = null
        loadError.value = '工单详情缺少有效 ID'
      } else {
        refreshNotice.value = '工单状态更新中，请稍候…'
      }
      return
    }

    const ticket = mapBackendRiskTicket({ ...row })
    const userId = ticket.userId

    let userDetail: unknown = null
    try {
      userDetail = await getAdminUserDetail(userId)
    } catch (e) {
      console.error('[TicketDetailView] getAdminUserDetail failed', e)
    }

    if (request !== detailRequest) return

    const user = mapBackendUser(userDetail, userId)
    if (ticket.userName) {
      user.username = ticket.userName
    }

    ticketData.value = {
      ticket,
      user,
      contextData: null,
      replies: row.replies.map(mapBackendReply)
    }
    loadError.value = ''
    refreshNotice.value = ''
  } catch (e) {
    if (request !== detailRequest) return
    if (readApiStatus(e) === 403 || readApiStatus(e) === 404) {
      ticketData.value = null
      loadError.value = '工单不存在或你已无权查看'
      return
    }
    if (isRefresh) {
      refreshNotice.value = '刷新失败，请返回列表查看'
      return
    }
    ticketData.value = null
    loadError.value = '加载工单详情失败，请返回列表重试'
  }
}

async function refreshTicketDetail() {
  const isInitial = ticketData.value == null
  if (isInitial) {
    loading.value = true
  } else {
    refreshing.value = true
  }
  try {
    await loadTicketDetail()
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(() => {
  void refreshTicketDetail()
})

watch(
  () => route.params.id,
  () => {
    ticketData.value = null
    replyContent.value = ''
    submitError.value = ''
    void refreshTicketDetail()
  }
)

function goBack() {
  router.push('/coach/tickets')
}

function goToUser() {
  if (ticketData.value?.user) {
    router.push(`/coach/users/${ticketData.value.user.id}`)
  }
}

function formatDate(dateStr: string) {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')} ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

async function submitReply() {
  const content = replyContent.value.trim()
  if (!content) return

  const ticket = ticketData.value?.ticket
  if (!ticket?.id || submitting.value || closing.value) return

  submitting.value = true
  submitNotice.value = ''
  submitError.value = ''
  refreshNotice.value = ''
  try {
    const result = await decideCoachRiskTicket(ticket.id, { action: 'reply', content })
    if (ticketData.value?.ticket.id !== ticket.id) return
    ticketData.value.ticket = mapBackendRiskTicket({ ...result })
    ticketData.value.replies = result.replies.map(mapBackendReply)
    replyContent.value = ''
    submitNotice.value = '工单反馈已提交'
  } catch (e) {
    if (ticketData.value?.ticket.id !== ticket.id) return
    submitError.value = readApiStatus(e) === 409
      ? '工单已关闭，无法添加回复。'
      : '未收到保存回执，请刷新确认后再试。'
    if ([403, 404, 409].includes(readApiStatus(e) ?? 0)) await loadTicketDetail()
  } finally {
    submitting.value = false
  }
}

const userAvatarLetter = computed(() => {
  const name = ticketData.value?.user?.username?.trim()
  if (!name) return 'U'
  const ch = name.charAt(0)
  return /[a-zA-Z]/.test(ch) ? ch.toUpperCase() : ch
})

async function closeTicket() {
  const ticket = ticketData.value?.ticket
  if (!ticket?.id || submitting.value || closing.value) return
  if (!confirm('确定关闭此工单？关闭后无法重新打开。')) return

  closing.value = true
  submitNotice.value = ''
  submitError.value = ''
  refreshNotice.value = ''
  try {
    const result = await decideCoachRiskTicket(ticket.id, { action: 'close' })
    if (ticketData.value?.ticket.id !== ticket.id) return
    ticketData.value.ticket = mapBackendRiskTicket({ ...result })
    ticketData.value.replies = result.replies.map(mapBackendReply)
    submitNotice.value = '工单已关闭'
  } catch (e) {
    if (ticketData.value?.ticket.id !== ticket.id) return
    submitError.value = '未收到关闭回执，请刷新确认后再试。'
    if ([403, 404].includes(readApiStatus(e) ?? 0)) await loadTicketDetail()
  } finally {
    closing.value = false
  }
}
</script>

<template>
  <div class="cdt-page">
    <div class="cdt-inner">
      <button class="back-btn" @click="goBack">← 返回工单列表</button>

        <LoadingSkeleton v-if="loading && !ticketData" type="card" />

        <template v-else-if="ticketData">
          <p v-if="submitError" class="cdt-status-banner" role="alert">{{ submitError }}</p>
          <p v-if="submitNotice" class="cdt-status-banner is-success" role="status">
            {{ submitNotice }}
          </p>
          <p
            v-else-if="refreshing || refreshNotice"
            class="cdt-status-banner"
            role="status"
          >
            {{ refreshNotice || '正在更新工单状态…' }}
          </p>
          <div class="ticket-detail-layout">
            <!-- Main Content -->
            <div class="main-column">
              <!-- Ticket Header -->
              <div class="ticket-header cdt-glass">
                <div class="header-top">
                  <h2 class="ticket-title">{{ ticketData.ticket.title }}</h2>
                  <TicketStatusTag :status="ticketData.ticket.status" />
                </div>
                <div class="header-meta">
                  <span class="meta-item">
                    <span class="meta-label">触发来源：</span>
                    {{ triggerLabels[ticketData.ticket.triggerType] }}
                  </span>
                  <span class="meta-item">
                    <span class="meta-label">创建时间：</span>
                    {{ formatDate(ticketData.ticket.createdAt) }}
                  </span>
                </div>
                <div class="header-risk">
                  <RiskBadge :level="ticketData.ticket.riskLevel" />
                </div>
              </div>

              <!-- Description -->
              <div class="ticket-section cdt-glass">
                <h3 class="section-title">工单描述</h3>
                <p class="section-content">
                  {{ ticketData.ticket.description || '无详细描述' }}
                </p>
              </div>

              <!-- Context Data -->
              <div v-if="ticketData.contextData" class="ticket-section cdt-glass">
                <h3 class="section-title">关联数据</h3>
                <div class="context-data">
                  <pre>{{ JSON.stringify(ticketData.contextData, null, 2) }}</pre>
                </div>
              </div>

              <!-- Replies -->
              <div class="ticket-section cdt-glass">
                <h3 class="section-title">回复记录</h3>
                <div v-if="ticketData.replies && ticketData.replies.length > 0" class="replies-list">
                  <div
                    v-for="reply in ticketData.replies"
                    :key="reply.id"
                    class="reply-item"
                  >
                    <div class="reply-header">
                      <span class="reply-author">{{ reply.coachName }}</span>
                      <span class="reply-time">{{ formatDate(reply.createdAt) }}</span>
                    </div>
                    <p class="reply-content">{{ reply.content }}</p>
                  </div>
                </div>
                <p v-else class="empty-hint">暂无回复</p>
              </div>

              <!-- Reply Form -->
              <div v-if="ticketData.ticket.status !== 'closed'" class="reply-form cdt-glass">
                <h3 class="section-title">添加回复</h3>
                <textarea
                  v-model="replyContent"
                  class="reply-textarea"
                  placeholder="输入回复内容..."
                  maxlength="4000"
                  rows="4"
                ></textarea>
                <div class="form-actions">
                  <button
                    class="btn btn-primary"
                    :disabled="submitting || closing || !replyContent.trim()"
                    @click="submitReply"
                  >
                    {{ submitting ? '发送中...' : '发送回复' }}
                  </button>
                  <button
                    v-if="ticketData.ticket.status !== 'closed'"
                    class="btn btn-secondary"
                    :disabled="submitting || closing"
                    @click="closeTicket"
                  >
                    {{ closing ? '关闭中...' : '关闭工单' }}
                  </button>
                </div>
              </div>
            </div>

            <!-- Sidebar -->
            <div class="side-column">
              <!-- User Info -->
              <div class="user-card cdt-glass" @click="goToUser">
                <h3 class="card-title">关联学员</h3>
                <div class="user-info">
                  <span class="user-avatar cdt-avatar" aria-hidden="true">{{ userAvatarLetter }}</span>
                  <div class="user-detail">
                    <span class="user-name">{{ ticketData.user?.username || '学员' }}</span>
                    <StageTag v-if="ticketData.user?.currentStage" :stage="ticketData.user.currentStage" />
                  </div>
                </div>
                <button class="btn btn-secondary btn-full mt-md">查看学员详情</button>
              </div>

              <!-- Quick Actions -->
              <div class="actions-card cdt-glass">
                <h3 class="card-title">快捷操作</h3>
                <div class="actions-list">
                  <button class="action-btn" @click="goToUser">
                    <svg class="cdt-action-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
                    查看学员记录
                  </button>
                </div>
              </div>
            </div>
          </div>
        </template>

        <EmptyState
          v-else-if="!loading && !refreshing"
          :title="emptyStateTitle"
          :description="emptyStateDescription"
        />
    </div>
  </div>
</template>

<style scoped>
.cdt-page {
  width: 100%;
  display: flex;
  justify-content: center;
  box-sizing: border-box;
  overflow: visible;
  font-family: inherit;
}

.cdt-inner {
  width: min(1560px, calc(100% - 64px));
  max-width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
  overflow: visible;
}

.cdt-status-banner {
  margin: 0 0 14px;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(148, 163, 184, 0.12);
  border: 1px solid rgba(148, 163, 184, 0.2);
  color: #cbd5e1;
  font-size: 14px;
  line-height: 1.5;
}

.cdt-status-banner.is-success {
  background: rgba(34, 197, 94, 0.12);
  border-color: rgba(34, 197, 94, 0.28);
  color: #bbf7d0;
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

.cdt-glass {
  background: rgba(15, 23, 42, 0.68);
  border: 1px solid rgba(125, 211, 252, 0.14);
  border-radius: 24px;
  box-shadow: 0 8px 32px -8px rgba(0, 0, 0, 0.45);
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
}

.ticket-detail-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(360px, 0.9fr);
  gap: 24px;
  width: 100%;
}

@media (max-width: 1024px) {
  .ticket-detail-layout {
    grid-template-columns: 1fr;
  }

  .side-column {
    order: -1;
  }

  .cdt-inner {
    width: min(1560px, calc(100% - 32px));
  }
}

.main-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.side-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ticket-header,
.ticket-section,
.reply-form {
  padding: 20px 24px;
}

.header-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 12px;
}

.ticket-title {
  font-size: 20px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0;
  font-family: inherit;
}

.header-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px 24px;
  margin-bottom: 12px;
}

.meta-item {
  font-size: 14px;
  color: #94a3b8;
}

.meta-label {
  color: #64748b;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #94a3b8;
  margin: 0 0 12px;
  font-family: inherit;
}

.section-content {
  font-size: 14px;
  line-height: 1.6;
  color: #e2e8f0;
  margin: 0;
}

.context-data {
  background: #07142f;
  padding: 12px;
  border: 1px solid rgba(125, 211, 252, 0.12);
  border-radius: 12px;
  overflow-x: auto;
}

.context-data pre {
  font-size: 12px;
  color: #94a3b8;
  margin: 0;
}

.replies-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.reply-item {
  padding: 14px 16px;
  background: #07142f;
  border: 1px solid rgba(125, 211, 252, 0.1);
  border-radius: 14px;
}

.reply-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.reply-author {
  font-size: 14px;
  font-weight: 600;
  color: #7dd3fc;
}

.reply-time {
  font-size: 12px;
  color: #64748b;
}

.reply-content {
  font-size: 14px;
  line-height: 1.6;
  color: #e2e8f0;
  margin: 0;
}

.empty-hint {
  font-size: 14px;
  color: #64748b;
}

.reply-textarea {
  width: 100%;
  padding: 12px 14px;
  font-size: 14px;
  font-family: inherit;
  color: #e2e8f0;
  background: rgba(7, 20, 47, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 14px;
  resize: vertical;
  margin-bottom: 16px;
}

.reply-textarea::placeholder {
  color: #64748b;
}

.reply-textarea:focus {
  outline: none;
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}

.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.user-card {
  padding: 20px;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.user-card:hover {
  border-color: rgba(56, 189, 248, 0.28);
  box-shadow: 0 12px 36px -10px rgba(0, 0, 0, 0.5);
}

.card-title {
  font-size: 12px;
  font-weight: 600;
  color: #94a3b8;
  margin: 0 0 12px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  font-family: inherit;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.cdt-avatar {
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 700;
  color: #c7d2fe;
  background: linear-gradient(145deg, rgba(56, 189, 248, 0.22), rgba(99, 102, 241, 0.28));
  border: 1px solid rgba(125, 211, 252, 0.28);
  border-radius: 50%;
  flex-shrink: 0;
}

.user-detail {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.user-name {
  font-size: 16px;
  font-weight: 600;
  color: #f1f5f9;
}

.actions-card {
  padding: 20px;
}

.actions-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 12px 14px;
  font-size: 14px;
  font-family: inherit;
  text-align: left;
  color: #e2e8f0;
  background: rgba(7, 20, 47, 0.65);
  border: 1px solid rgba(125, 211, 252, 0.16);
  border-radius: 14px;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.action-btn:hover {
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.12);
  border-color: rgba(56, 189, 248, 0.32);
}

.cdt-action-icon {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  color: #7dd3fc;
}

.cdt-inner :deep(.btn-primary) {
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.22);
  border: 1px solid rgba(56, 189, 248, 0.4);
}

.cdt-inner :deep(.btn-primary:hover:not(:disabled)) {
  background: rgba(56, 189, 248, 0.32);
}

.cdt-inner :deep(.btn-secondary) {
  color: #cbd5e1;
  background: rgba(148, 163, 184, 0.1);
  border: 1px solid rgba(148, 163, 184, 0.22);
}

.cdt-inner :deep(.btn-secondary:hover:not(:disabled)) {
  color: #e2e8f0;
  background: rgba(148, 163, 184, 0.16);
  border-color: rgba(125, 211, 252, 0.28);
}

.cdt-inner :deep(.btn-full) {
  width: 100%;
}
</style>
