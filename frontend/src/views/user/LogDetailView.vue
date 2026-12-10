<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import StageTag from '@/components/common/StageTag.vue'
import CompletionTag from '@/components/common/CompletionTag.vue'
import PainScoreBadge from '@/components/common/PainScoreBadge.vue'
import RiskAlert from '@/components/common/RiskAlert.vue'
import FileUpload from '@/components/form/FileUpload.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { getTrainingLogs, normalizeTrainingLogList } from '@/api/trainingLogs'
import { useAuthStore } from '@/stores/auth'
import { getOptionalUserId } from '@/utils/authUser'
import {
  parseInstabilityStatusFromRow,
  parseSwellingChangeFromRow,
  type TrainingLog
} from '@/api/types'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const { user } = storeToRefs(authStore)

const loading = ref(true)
const log = ref<TrainingLog | null>(null)
const showUpload = ref(false)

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

function mapBackendRowToLog(row: Record<string, unknown>): TrainingLog {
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
    videoId: undefined
  }
}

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

onMounted(async () => {
  try {
    const id = Number(route.params.id)
    if (!Number.isFinite(id) || id <= 0) {
      log.value = null
      return
    }
    const userId = getOptionalUserId(user.value)
    if (!userId) {
      log.value = null
      return
    }
    const raw = await getTrainingLogs({ user_id: userId })
    const list = normalizeTrainingLogList(raw)
    const row = list.find((r) => Number((r as Record<string, unknown>).id) === id) as
      | Record<string, unknown>
      | undefined
    log.value = row ? mapBackendRowToLog(row) : null
  } catch (e) {
    console.error('[LogDetailView] getTrainingLogs failed', e)
    log.value = null
  } finally {
    loading.value = false
  }
})

function goBack() {
  router.push('/logs')
}

function handleVideoUpload(file: File) {
  console.log('Video uploaded:', file.name)
  showUpload.value = false
}
</script>

<template>
  <div class="log-detail-page">
    <main class="page-content">
      <button class="back-btn" @click="goBack">← 返回列表</button>

      <LoadingSkeleton v-if="loading" type="card" />

      <template v-else-if="log">
        <!-- Header -->
        <div class="detail-header">
          <div class="header-date">{{ log.logDate }}</div>
          <StageTag :stage="log.stage" />
        </div>

        <!-- Risk Alert -->
        <RiskAlert
          v-if="log.riskLevel === 'high'"
          level="high"
          message="已通知教练"
          class="mb-lg"
        />

        <!-- Content Card -->
        <div class="detail-card card">
          <h3 class="card-title">训练内容</h3>
          <p class="card-content">{{ log.content }}</p>
        </div>

        <!-- Stats Grid -->
        <div class="stats-grid">
          <div class="stat-card card">
            <span class="stat-label">完成情况</span>
            <CompletionTag :status="log.completionStatus" />
          </div>
          <div class="stat-card card">
            <span class="stat-label">疼痛评分</span>
            <PainScoreBadge :score="log.painScore" />
          </div>
          <div class="stat-card card">
            <span class="stat-label">肿胀变化</span>
            <span class="stat-value">{{ swellingLabels[log.swellingChange] }}</span>
          </div>
          <div class="stat-card card">
            <span class="stat-label">不稳感</span>
            <span class="stat-value">{{ instabilityLabels[log.instabilityStatus] }}</span>
          </div>
          <div class="stat-card card">
            <span class="stat-label">疲劳程度</span>
            <span class="stat-value">{{ log.fatigueLever }}/5</span>
          </div>
          <div class="stat-card card">
            <span class="stat-label">教练查看</span>
            <span class="stat-value">{{ log.needCoachReview ? '是' : '否' }}</span>
          </div>
        </div>

        <!-- Note -->
        <div v-if="log.note" class="detail-card card">
          <h3 class="card-title">备注</h3>
          <p class="card-content">{{ log.note }}</p>
        </div>

        <!-- Video Section -->
        <div class="video-section card">
          <h3 class="card-title">训练视频</h3>
          <template v-if="log.videoId">
            <video controls class="video-player">
              <source src="" type="video/mp4" />
              您的浏览器不支持视频播放
            </video>
          </template>
          <template v-else>
            <div v-if="!showUpload" class="video-placeholder">
              <span class="placeholder-text">暂无视频</span>
              <button class="btn btn-secondary" @click="showUpload = true">
                上传视频
              </button>
            </div>
            <FileUpload
              v-else
              variant="video"
              @upload="handleVideoUpload"
            />
          </template>
        </div>
      </template>

      <EmptyState
        v-else
        title="日志不存在"
        description="该训练日志可能已被删除"
      />
    </main>
  </div>
</template>

<script lang="ts">
import EmptyState from '@/components/common/EmptyState.vue'
export default {
  components: { EmptyState }
}
</script>

<style scoped>
.log-detail-page {
  width: 100%;
}

.page-content {
  max-width: 800px;
  margin: 0 auto;
  padding: var(--spacing-32) var(--spacing-24);
}

.back-btn {
  display: inline-flex;
  align-items: center;
  padding: 8px 0;
  margin: 8px 0 16px;
  font-size: 14px;
  color: var(--color-primary);
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.header-date {
  font-size: 20px;
  font-weight: 600;
}

.detail-card {
  margin-bottom: 16px;
}

.card-title {
  font-size: 14px;
  color: var(--color-text-secondary);
  margin-bottom: 8px;
}

.card-content {
  font-size: 14px;
  line-height: 1.6;
  color: var(--color-text-primary);
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}

.stat-card {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.stat-label {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.stat-value {
  font-size: 14px;
  font-weight: 500;
  color: var(--color-text-primary);
}

.video-section {
  margin-bottom: 16px;
}

.video-player {
  width: 100%;
  border-radius: 8px;
  background-color: #000;
}

.video-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px;
  background-color: var(--color-bg-page);
  border-radius: 8px;
}

.placeholder-text {
  font-size: 14px;
  color: var(--color-text-secondary);
}
</style>
