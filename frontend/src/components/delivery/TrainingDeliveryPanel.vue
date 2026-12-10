<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { isAxiosError } from 'axios'
import {
  assignDeliveryTask,
  completeLesson,
  getDelivery,
  recordDeliveryReport,
  saveDeliveryFeedback,
  type DeliveryWorkspace,
  type FeedbackInput,
  type FeedbackPhase,
  type ReportInput
} from '@/api/delivery'
import { readApiError } from '@/api/users'
import { campNames } from '@/components/camps/campPreview'
import DeliveryTaskCard from './DeliveryTaskCard.vue'
import TaskVideoPanel from './TaskVideoPanel.vue'

const props = defineProps<{ learnerId?: number }>()
const coach = computed(() => props.learnerId !== undefined)
const workspace = ref<DeliveryWorkspace>()
const loading = ref(true)
const busy = ref(false)
const needsRefresh = ref(false)
const note = ref('')
const error = ref('')
const selectedLesson = ref<number | 'personal' | ''>('')
const taskTitle = ref('')
const taskInstructions = ref('')
let taskRequest: { payload: string; id: string } | undefined

async function load() {
  if (busy.value) return
  loading.value = true
  error.value = ''
  note.value = ''
  try {
    workspace.value = await getDelivery(props.learnerId)
    needsRefresh.value = false
  } catch (cause) {
    if (isAxiosError(cause) && [401, 403, 404].includes(cause.response?.status ?? 0)) {
      workspace.value = undefined
    }
    error.value = readApiError(cause, '课程与训练暂时无法加载，请稍后重试')
  } finally {
    loading.value = false
  }
}

async function submit(write: () => Promise<DeliveryWorkspace>, message: string) {
  if (busy.value || loading.value || needsRefresh.value) return false
  busy.value = true
  error.value = ''
  note.value = ''
  try {
    workspace.value = await write()
    note.value = message
    return true
  } catch (cause) {
    if (isAxiosError(cause)) {
      const status = cause.response?.status
      needsRefresh.value = !status || status >= 500
      if (status === 401 || status === 403) workspace.value = undefined
    }
    error.value = needsRefresh.value
      ? '暂未收到保存回执。请先刷新记录核对结果。'
      : readApiError(cause, '保存未完成，请核对后重试')
    return false
  } finally {
    busy.value = false
  }
}

function finishLesson(lessonId: number) {
  return submit(() => completeLesson(lessonId), '学习记录已保存。')
}

function saveFeedback(taskId: number, phase: FeedbackPhase, input: FeedbackInput) {
  return submit(() => saveDeliveryFeedback(taskId, phase, input), `${phase} 反馈已保存。`)
}

async function assignTask() {
  const learnerId = props.learnerId
  const lessonId = selectedLesson.value
  const title = taskTitle.value.trim()
  const instructions = taskInstructions.value.trim()
  if (learnerId === undefined || !workspace.value?.can_assign_task || lessonId === '' || !title || !instructions) return
  if (lessonId === 'personal' && !workspace.value?.can_assign_personal_task) return

  const task = { lesson_id: lessonId === 'personal' ? null : lessonId, title, instructions }
  const payload = JSON.stringify(task)
  if (taskRequest?.payload !== payload) taskRequest = { payload, id: crypto.randomUUID() }
  const requestId = taskRequest.id
  const assigned = await submit(
    () => assignDeliveryTask(learnerId, { ...task, request_id: requestId }),
    '训练卡已保存，学员可以查看。'
  )
  if (assigned) {
    selectedLesson.value = ''
    taskTitle.value = ''
    taskInstructions.value = ''
    taskRequest = undefined
  }
}

function saveReport(taskId: number, report: ReportInput) {
  const learnerId = props.learnerId
  if (learnerId === undefined) return
  return submit(() => recordDeliveryReport(learnerId, taskId, report), '教练判定与阶段报告已保存，学员可以查看。')
}

onMounted(load)
</script>

<template>
  <section class="delivery-panel" :class="{ 'delivery-panel-coach': coach }">
    <header class="delivery-heading">
      <h2>{{ coach ? '课程与训练交付' : '课程与训练' }}</h2>
      <button v-if="workspace" type="button" :disabled="busy || loading" @click="load">刷新记录</button>
    </header>
    <p v-if="loading" role="status">正在加载课程与训练记录…</p>
    <p v-if="busy" role="status">正在保存，请稍候…</p>
    <p v-if="error" class="delivery-error" role="alert">{{ error }}</p>
    <p v-if="note" role="status">{{ note }}</p>
    <button v-if="!loading && !workspace" type="button" @click="load">重新加载</button>

    <template v-if="workspace">
      <section>
        <h3>已开放的课程</h3>
        <p v-if="!workspace.lessons.length">当前没有已开放的课程。可查看训练营筛查和开通状态。</p>
        <details v-for="lesson in workspace.lessons" :key="lesson.id" class="delivery-lesson">
          <summary>
            <strong>{{ lesson.title }}</strong>
            <span>{{ campNames[lesson.camp] }} · {{ lesson.completed_at ? '已学习' : '待学习' }}</span>
          </summary>
          <p class="delivery-lesson-body">{{ lesson.body }}</p>
          <p class="delivery-course-version">课程版本 {{ lesson.version }}</p>
          <button v-if="!coach && !lesson.completed_at" type="button" :disabled="busy || loading || needsRefresh" @click="finishLesson(lesson.id)">
            标记已学习
          </button>
        </details>
      </section>

      <form
        v-if="coach && workspace.can_assign_task && (workspace.lessons.length || workspace.can_assign_personal_task)"
        class="delivery-assignment"
        @submit.prevent="assignTask"
      >
        <fieldset :disabled="busy || loading || needsRefresh">
          <legend>分配训练卡</legend>
          <label>
            对应课程或服务
            <select v-model="selectedLesson" required>
              <option disabled value="">请选择</option>
              <option v-for="lesson in workspace.lessons" :key="lesson.id" :value="lesson.id">
                {{ campNames[lesson.camp] }} · {{ lesson.title }}
              </option>
              <option v-if="workspace.can_assign_personal_task" value="personal">私人陪跑个案任务</option>
            </select>
          </label>
          <label>
            训练卡标题
            <input v-model="taskTitle" maxlength="160" required />
          </label>
          <label>
            训练任务、已确认的限制和记录要求
            <textarea v-model="taskInstructions" rows="3" maxlength="2000" required />
          </label>
          <button type="submit" :disabled="selectedLesson === '' || !taskTitle.trim() || !taskInstructions.trim()">下发训练卡</button>
        </fieldset>
      </form>

      <section class="delivery-task-list">
        <h3>训练卡与阶段报告</h3>
        <p v-if="!workspace.tasks.length">{{ coach ? '当前还没有下发训练卡。' : '教练下发训练卡后，会显示在这里。' }}</p>
        <DeliveryTaskCard
          v-for="task in workspace.tasks"
          :key="task.id"
          :task="task"
          :coach="coach"
          :busy="busy || loading || needsRefresh"
          @feedback="(phase, data) => saveFeedback(task.id, phase, data)"
          @report="data => saveReport(task.id, data)"
        >
          <template #video>
            <TaskVideoPanel
              v-if="!coach || task.can_review"
              :task-id="task.id"
              :learner-id="learnerId"
              :can-submit="!coach && task.can_submit"
              :allow-observation="task.allows_limited_calf"
            />
          </template>
        </DeliveryTaskCard>
      </section>
    </template>
  </section>
</template>

<style scoped>
.delivery-panel {
  --delivery-border: rgba(91, 103, 115, .35);
  --delivery-control: #f8fafc;
  --delivery-error: #95243c;
  display: grid;
  gap: 18px;
  padding: clamp(16px, 3vw, 24px);
  border: 1px solid var(--delivery-border);
  border-radius: var(--radius-cards);
  background: var(--camp-surface);
  color: var(--color-ink-pure);
}

.delivery-panel-coach {
  --delivery-border: rgba(148, 163, 184, .32);
  --delivery-control: #1e293b;
  --delivery-error: #fda4af;
  color: #e2e8f0;
  background: #111827;
}

.delivery-panel h2, .delivery-panel h3, .delivery-panel p { margin: 0; color: inherit; }
.delivery-panel h2 { font-size: 1.25rem; }
.delivery-panel h3 { margin-bottom: 8px; font-size: 1rem; }
.delivery-heading { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.delivery-panel .delivery-error { color: var(--delivery-error); }
.delivery-lesson { margin-top: 8px; padding: 10px 12px; border: 1px solid var(--delivery-border); border-radius: 8px; }
.delivery-lesson summary { cursor: pointer; }
.delivery-lesson summary span { margin-left: 8px; font-size: .875rem; }
.delivery-panel .delivery-lesson-body { margin-block: 8px; white-space: pre-wrap; overflow-wrap: anywhere; }
.delivery-panel .delivery-course-version { margin-bottom: 8px; font-size: .875rem; }
.delivery-task-list { display: grid; gap: 12px; min-width: 0; }
.delivery-assignment { padding: 12px; border: 1px solid var(--delivery-border); border-radius: 8px; }

.delivery-panel :deep(fieldset) { display: grid; gap: 8px; margin: 0; padding: 0; border: 0; min-width: 0; }
.delivery-panel :deep(legend) { margin-bottom: 8px; font-weight: 700; }
.delivery-panel :deep(label) { display: grid; gap: 4px; }
.delivery-panel :deep(input),
.delivery-panel :deep(textarea),
.delivery-panel :deep(select),
.delivery-panel :deep(button) {
  max-width: 100%;
  min-height: 40px;
  padding: 6px 10px;
  border: 1px solid var(--delivery-border);
  border-radius: 6px;
  background: var(--delivery-control);
  color: inherit;
  font: inherit;
}

.delivery-panel :deep(button) { justify-self: start; cursor: pointer; }
.delivery-panel :deep(button:disabled) { opacity: .55; cursor: default; }
</style>
