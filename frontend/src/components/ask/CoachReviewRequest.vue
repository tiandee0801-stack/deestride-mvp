<script setup lang="ts">
import { ref } from 'vue'
import { requestCoachReview, type CoachReviewReceipt, type RiskTicketStatus } from '@/api/riskTickets'
import { readApiError } from '@/api/users'

const props = defineProps<{
  logId: number
  question: string
  taskId?: number
  taskTitle?: string
}>()
const reviewing = ref(false)
const pending = ref(false)
const error = ref('')
const receipt = ref<CoachReviewReceipt>()
const statuses: Record<RiskTicketStatus, string> = {
  open: '等待教练处理',
  processing: '正在处理',
  replied: '教练已回复',
  closed: '工单已关闭'
}

async function submit() {
  if (!reviewing.value || pending.value || receipt.value) return
  pending.value = true
  error.value = ''
  try {
    const result = await requestCoachReview({ log_id: props.logId, training_task_id: props.taskId })
    if (!Number.isSafeInteger(result?.ticket_id) || result.ticket_id <= 0 || !statuses[result.status]) {
      error.value = '未收到有效回执。可重试并核对同一条请求。'
      return
    }
    receipt.value = result
    reviewing.value = false
  } catch (cause) {
    error.value = readApiError(cause, '暂未收到提交回执。重试会核对同一条请求。')
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="coach-review">
    <template v-if="receipt">
      <p role="status">
        {{ receipt.created ? '训练调整复核已提交' : '已找到这条复核工单' }} · {{ statuses[receipt.status] }}
      </p>
      <router-link :to="{ name: 'tickets', query: { ticket: receipt.ticket_id } }">查看复核工单</router-link>
    </template>
    <button v-else-if="!reviewing" type="button" aria-expanded="false" @click="reviewing = true">
      请教练复核
    </button>
    <section v-else class="coach-review-preview" aria-label="复核提交预览">
      <h3>复核提交预览</h3>
      <p>确认后会建立「训练调整复核」工单，教练可在工作台查看。</p>
      <p><strong>你提出的问题</strong></p>
      <p class="coach-review-question">{{ question }}</p>
      <p v-if="taskId"><strong>关联训练</strong> {{ taskTitle || ('训练卡 #' + taskId) }}</p>
      <p v-if="error" class="coach-review-error" role="alert">{{ error }}</p>
      <div class="coach-review-actions">
        <button type="button" :disabled="pending" @click="submit">
          {{ pending ? '提交中…' : '确认提交复核' }}
        </button>
        <button type="button" :disabled="pending" @click="reviewing = false">取消</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.coach-review { margin-top: 8px; font-size: .875rem; color: #194b36; }
.coach-review p { margin: 0; color: inherit; }
.coach-review a { display: inline-block; margin-top: 5px; color: inherit; text-decoration: underline; }
.coach-review-preview {
  display: grid;
  gap: 8px;
  padding: 12px;
  border: 1px solid #bdd4c4;
  border-radius: 10px;
  background: #f5f9f6;
}
.coach-review-preview h3 { margin: 0; font-size: .9375rem; color: inherit; }
.coach-review-question { white-space: pre-wrap; overflow-wrap: anywhere; }
.coach-review-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.coach-review button {
  min-height: 40px;
  padding: 4px 10px;
  border: 1px solid #a5bcae;
  border-radius: 8px;
  background: #fff;
  color: inherit;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.coach-review button:disabled { opacity: .6; cursor: wait; }
.coach-review .coach-review-error { color: #9f1938; }
</style>
