<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import StageTag from '@/components/common/StageTag.vue'
import RiskBadge from '@/components/common/RiskBadge.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import CoachDarkSelect from '@/components/common/CoachDarkSelect.vue'
import { getAdminUsers } from '@/api/admin'

type StageValue = 'protect' | 'recover' | 'strengthen' | 'return'

type AdminUserRow = {
  id: number
  username: string
  nickname: string
  phone: string
  displayStage: string
  currentStage: StageValue
  trainingDay: number
  role: string
  createdAt: string
  updatedAt: string
  lastCheckinDate: string
  lastActiveAt: string
  riskLevel: 'high' | 'medium' | 'low'
  latestPainScore?: number
}

const LOADING_DELAY_MS = 300

const router = useRouter()
const loading = ref(true)
const showLoading = ref(false)
let loadingTimer: ReturnType<typeof setTimeout> | undefined

const users = ref<AdminUserRow[]>([])
const searchQuery = ref('')
const stageFilter = ref('all')
const sortBy = ref('recent')
const loadError = ref('')

function isLearnerRole(role: string): boolean {
  return role === 'user' || role === 'student'
}

const stageOptions = [
  { value: 'all', label: '全部阶段' },
  { value: 'protect', label: '保护期' },
  { value: 'recover', label: '恢复期' },
  { value: 'strengthen', label: '强化期' },
  { value: 'return', label: '重返期' }
]

const sortOptions = [
  { value: 'recent', label: '最近活跃' },
  { value: 'risk', label: '风险优先' },
  { value: 'name', label: '按姓名' }
]

function mapCurrentStage(stage?: string): StageValue {
  if (!stage || stage === '待评估' || stage === '未建档') return 'recover'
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

function mapBackendAdminUser(row: Record<string, unknown>) {
  const id = Number(row.id ?? 0)
  const nickname = row.nickname != null ? String(row.nickname) : ''
  const displayStage = row.display_stage != null
    ? String(row.display_stage)
    : (row.current_stage != null ? String(row.current_stage) : '待评估')
  const createdAt =
    typeof row.created_at === 'string'
      ? row.created_at
      : String(row.created_at ?? '')
  const updatedAt =
    typeof row.updated_at === 'string'
      ? row.updated_at
      : String(row.updated_at ?? '')

  return {
    id,
    username: nickname || `学员 #${id}`,
    nickname,
    phone: row.phone != null ? String(row.phone) : '',
    displayStage,
    currentStage: mapCurrentStage(displayStage),
    trainingDay: Number(row.consecutive_days ?? row.training_day ?? 0),
    role: row.role != null ? String(row.role) : 'student',
    createdAt,
    updatedAt,
    lastCheckinDate:
      row.latest_checkin_date != null ? String(row.latest_checkin_date) : '',
    lastActiveAt: String(row.latest_checkin_date ?? updatedAt ?? createdAt),
    riskLevel: 'low' as const,
    latestPainScore:
      row.latest_pain_score != null ? Number(row.latest_pain_score) : undefined
  }
}

function parseSortTime(value: string): number {
  if (!value) return 0
  const normalized = value.length <= 10 ? `${value}T23:59:59` : value
  const time = new Date(normalized).getTime()
  return Number.isFinite(time) ? time : 0
}

function compareByRecentActive(a: AdminUserRow, b: AdminUserRow): number {
  const aHasCheckin = !!a.lastCheckinDate
  const bHasCheckin = !!b.lastCheckinDate
  if (aHasCheckin !== bHasCheckin) {
    return aHasCheckin ? -1 : 1
  }

  const aTime = parseSortTime(
    aHasCheckin ? a.lastCheckinDate : a.updatedAt || a.createdAt
  )
  const bTime = parseSortTime(
    bHasCheckin ? b.lastCheckinDate : b.updatedAt || b.createdAt
  )
  if (bTime !== aTime) return bTime - aTime
  return b.id - a.id
}

function compareByRiskThenRecent(a: AdminUserRow, b: AdminUserRow): number {
  const riskOrder = { high: 0, medium: 1, low: 2 }
  const riskDiff =
    (riskOrder[a.riskLevel] ?? 2) - (riskOrder[b.riskLevel] ?? 2)
  if (riskDiff !== 0) return riskDiff
  return compareByRecentActive(a, b)
}

function userInitial(name: string) {
  const t = (name || '学').trim()
  return t.charAt(0).toUpperCase()
}

const filteredUsers = computed(() => {
  let result = users.value

  if (searchQuery.value) {
    const query = searchQuery.value.toLowerCase()
    result = result.filter(u =>
      u.username.toLowerCase().includes(query) ||
      u.phone?.includes(query)
    )
  }

  if (stageFilter.value !== 'all') {
    result = result.filter(u => u.currentStage === stageFilter.value)
  }

  if (sortBy.value === 'risk') {
    result = [...result].sort(compareByRiskThenRecent)
  } else if (sortBy.value === 'recent') {
    result = [...result].sort(compareByRecentActive)
  } else if (sortBy.value === 'name') {
    result = [...result].sort((a, b) => a.username.localeCompare(b.username))
  }

  return result
})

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
    const raw = await getAdminUsers()
    const list = Array.isArray(raw) ? raw : []
    users.value = list
      .map((row) => mapBackendAdminUser(row as Record<string, unknown>))
      .filter((u) => isLearnerRole(u.role))
  } catch {
    loadError.value = '暂时无法加载已分配学员，请稍后重试'
    users.value = []
  } finally {
    endLoading()
  }
})

onUnmounted(() => {
  if (loadingTimer) clearTimeout(loadingTimer)
})

function goToUser(id: number) {
  router.push(`/coach/users/${id}`)
}

function formatLastActive(dateStr: string) {
  if (!dateStr) return '从未'
  const date = new Date(dateStr)
  const now = new Date()
  const diff = now.getTime() - date.getTime()
  const days = Math.floor(diff / (1000 * 60 * 60 * 24))

  if (days === 0) return '今天'
  if (days === 1) return '昨天'
  if (days < 7) return `${days}天前`
  return `${date.getMonth() + 1}月${date.getDate()}日`
}
</script>

<template>
  <div class="clp-page">
    <div class="clp-inner">
      <div class="clp-filters">
        <input
          v-model="searchQuery"
          type="text"
          class="clp-input clp-input-grow"
          placeholder="搜索学员姓名或手机号..."
        />

        <CoachDarkSelect v-model="stageFilter" :options="stageOptions" />

        <CoachDarkSelect v-model="sortBy" :options="sortOptions" />
      </div>

      <p v-if="loadError" class="clp-action-error" role="alert">{{ loadError }}</p>

      <p class="clp-meta">共 {{ filteredUsers.length }} 名学员</p>

      <div v-if="showLoading" class="coach-loading-soft" aria-live="polite">
        加载中...
      </div>

      <template v-else-if="!loading">
        <div v-if="filteredUsers.length > 0" class="clp-table-panel">
          <table class="clp-table">
            <thead>
              <tr>
                <th>学员</th>
                <th>阶段</th>
                <th>风险</th>
                <th>最近打卡</th>
                <th>疼痛分</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="user in filteredUsers"
                :key="user.id"
                @click="goToUser(user.id)"
              >
                <td>
                  <div class="clp-user-cell">
                    <span class="clp-user-avatar" aria-hidden="true">{{
                      userInitial(user.username)
                    }}</span>
                    <div class="clp-user-info">
                      <span class="clp-user-name">{{ user.username }}</span>
                      <span class="clp-user-phone">{{ user.phone || '未绑定手机' }}</span>
                    </div>
                  </div>
                </td>
                <td>
                  <StageTag
                    v-if="user.displayStage !== '待评估' && user.displayStage !== '未建档'"
                    :stage="user.currentStage"
                  />
                  <span v-else class="clp-text-muted">{{ user.displayStage || '待评估' }}</span>
                </td>
                <td>
                  <RiskBadge :level="user.riskLevel || 'low'" />
                </td>
                <td>
                  <span class="clp-text-muted">{{ formatLastActive(user.lastActiveAt) }}</span>
                </td>
                <td>
                  <span :class="['clp-pain', { 'is-high': (user.latestPainScore ?? 0) >= 7 }]">
                    {{ user.latestPainScore ?? '-' }}
                  </span>
                </td>
                <td>
                  <div class="clp-actions">
                    <button type="button" class="clp-btn clp-btn-ghost" @click.stop="goToUser(user.id)">
                      查看详情
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <EmptyState
          v-else-if="!loadError"
          title="暂无已分配学员"
          description="学员分配后将在此显示"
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

.clp-filters {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.clp-input,
.clp-select {
  padding: 10px 16px;
  font-size: 14px;
  font-family: inherit;
  color: #e2e8f0;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 12px;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.clp-input::placeholder {
  color: #64748b;
}

.clp-input:focus,
.clp-select:focus {
  outline: none;
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}

.clp-input-grow {
  flex: 1;
  min-width: 200px;
}

.clp-select {
  min-width: 120px;
  cursor: pointer;
}

.clp-select option {
  background: #0f172a;
  color: #e2e8f0;
}

.clp-meta {
  margin: 0 0 16px;
  font-size: 14px;
  color: #64748b;
}

.clp-action-error {
  margin: 0 0 12px;
  font-size: 13px;
  color: #fda4af;
}

.clp-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.clp-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.clp-btn-primary {
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 600;
  color: #0f172a;
  background: linear-gradient(180deg, #7dd3fc 0%, #38bdf8 100%);
  border: 1px solid rgba(125, 211, 252, 0.55);
}

.clp-btn-primary:hover:not(:disabled) {
  filter: brightness(1.05);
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

.clp-table td {
  padding: 16px 18px;
  border-top: 1px solid rgba(148, 163, 184, 0.08);
  font-size: 14px;
  color: #e2e8f0;
}

.clp-user-cell {
  display: flex;
  align-items: center;
  gap: 12px;
}

.clp-user-avatar {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
  font-weight: 700;
  color: #c7d2fe;
  background: rgba(99, 102, 241, 0.2);
  border: 1px solid rgba(129, 140, 248, 0.35);
  border-radius: 12px;
  flex-shrink: 0;
}

.clp-user-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.clp-user-name {
  font-weight: 600;
  color: #f1f5f9;
}

.clp-user-phone {
  font-size: 12px;
  color: #64748b;
}

.clp-text-muted {
  color: #94a3b8;
}

.clp-pain {
  font-weight: 600;
  color: #e2e8f0;
}

.clp-pain.is-high {
  color: #fda4af;
}

.clp-btn {
  font-family: inherit;
  cursor: pointer;
  border-radius: 10px;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.clp-btn-ghost {
  padding: 6px 14px;
  font-size: 12px;
  font-weight: 500;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.1);
  border: 1px solid rgba(56, 189, 248, 0.28);
}

.clp-btn-ghost:hover {
  color: #bae6fd;
  background: rgba(56, 189, 248, 0.18);
  border-color: rgba(125, 211, 252, 0.4);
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

.clp-page :deep(.empty-icon) {
  color: #64748b;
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
    min-width: 700px;
  }
}
</style>
