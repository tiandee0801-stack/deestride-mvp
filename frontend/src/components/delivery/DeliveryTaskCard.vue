<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import type {
  DeliveryFeedback,
  DeliveryTask,
  FeedbackInput,
  FeedbackPhase,
  ReportDecision,
  ReportInput,
  StageDecision
} from '@/api/delivery'
import { campNames } from '@/components/camps/campPreview'

const router = useRouter()
const props = defineProps<{ task: DeliveryTask; coach: boolean; busy: boolean }>()
const emit = defineEmits<{
  feedback: [phase: FeedbackPhase, data: FeedbackInput]
  report: [data: ReportInput]
}>()

const phases: { code: FeedbackPhase; label: string }[] = [
  { code: 'T0', label: '训练前' },
  { code: 'T1', label: '训练中' },
  { code: 'T2', label: '训练后' },
  { code: 'T3', label: '次日' }
]
const drafts = reactive<Record<FeedbackPhase, { time: string; notes: string }>>({
  T0: { time: '', notes: '' },
  T1: { time: '', notes: '' },
  T2: { time: '', notes: '' },
  T3: { time: '', notes: '' }
})
const saved = computed(() => Object.fromEntries(props.task.feedback.map(row => [row.phase, row])) as
  Partial<Record<FeedbackPhase, DeliveryFeedback>>)
const missing = computed(() => phases.filter(phase => !saved.value[phase.code]))
const current = computed(() => props.task.reports.find(report => report.is_current))
const past = computed(() => props.task.reports.filter(report => !report.is_current))
const decision = ref<StageDecision | ''>('')
const summary = ref('')
const timeError = ref('')
const reportLabels: Record<ReportDecision, string> = {
  PASS: '阶段通过（PASS）',
  HOLD: '阶段暂缓（HOLD）',
  REGRESS: '退阶（REGRESS）',
  STOP: '停止（STOP）',
  completed: '既有记录 · 教练已复核',
  needs_follow_up: '既有记录 · 待补充'
}

function needsFullFeedback(value: StageDecision | ''): boolean {
  return value === 'PASS' || value === 'REGRESS'
}

function toLocalInput(iso: string): string {
  const date = new Date(iso)
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return Number.isNaN(local.getTime()) ? '' : local.toISOString().slice(0, 19)
}

function toOccurredAt(date: Date): string {
  const offset = -date.getTimezoneOffset()
  const hours = String(Math.floor(Math.abs(offset) / 60)).padStart(2, '0')
  const minutes = String(Math.abs(offset) % 60).padStart(2, '0')
  const sign = offset >= 0 ? '+' : '-'
  return `${toLocalInput(date.toISOString())}${sign}${hours}:${minutes}`
}

function reportEvidence(feedback: DeliveryFeedback[]): string {
  return feedback.map(row => `${row.phase} 第 ${row.revision} 次记录`).join('、')
}

function displayTime(iso: string): string {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleString('zh-CN', { timeZoneName: 'short' })
}

watch(saved, (next, previous) => {
  for (const { code } of phases) {
    const row = next[code]
    if (row && row.revision !== previous?.[code]?.revision) {
      drafts[code].time = toLocalInput(row.occurred_at)
      drafts[code].notes = row.notes
    }
  }
}, { immediate: true })

watch(current, (report, previous) => {
  if (report && report.version !== previous?.version) {
    decision.value = ''
    summary.value = report.summary
  }
}, { immediate: true })

function submitFeedback(phase: FeedbackPhase) {
  if (props.busy || !props.task.can_submit) return
  timeError.value = ''
  const draft = drafts[phase]
  const occurred = new Date(draft.time)
  if (Number.isNaN(occurred.getTime()) || toLocalInput(occurred.toISOString()).slice(0, 16) !== draft.time.slice(0, 16)) {
    timeError.value = '请填写有效的实际发生时间。'
    return
  }
  if (!draft.notes.trim()) return
  emit('feedback', phase, { occurred_at: toOccurredAt(occurred), notes: draft.notes.trim() })
}

function askAboutTask() {
  if (props.coach || !props.task.can_submit || props.busy) return
  const hasDraft = phases.some(({ code }) => {
    const row = saved.value[code]
    return drafts[code].time.slice(0, 16) !== (row ? toLocalInput(row.occurred_at).slice(0, 16) : '')
      || drafts[code].notes !== (row?.notes ?? '')
  })
  if (hasDraft && !window.confirm('这张训练卡有未保存的反馈。离开后需要重新填写，是否继续？')) return
  void router.push({ name: 'chat', query: { training_task_id: props.task.id } })
}

function submitReport() {
  const stage = decision.value
  if (props.busy || !stage || !summary.value.trim()) return
  if (needsFullFeedback(stage) && missing.value.length) return
  emit('report', { decision: stage, summary: summary.value.trim() })
}
</script>

<template>
  <article class="delivery-task">
    <header class="delivery-task-heading">
      <p>
        {{ campNames[task.camp] }}
        <template v-if="task.lesson_title"> · {{ task.lesson_title }} · 课程版本 {{ task.lesson_version }}</template>
      </p>
      <h3>{{ task.title }}</h3>
      <p>下发于 <time :datetime="task.assigned_at">{{ displayTime(task.assigned_at) }}</time></p>
    </header>
    <section>
      <h4>训练卡</h4>
      <p class="delivery-preserve">{{ task.instructions }}</p>
      <button v-if="!coach && task.can_submit" class="delivery-ask" type="button" :disabled="busy" @click="askAboutTask">
        问这个训练
      </button>
    </section>

    <slot name="video" />

    <section>
      <h4>四时点反馈</h4>
      <p v-if="missing.length" class="delivery-follow-up">
        待补 {{ missing.map(phase => phase.label).join('、') }}反馈。
        <template v-if="missing.some(phase => phase.code === 'T3')">缺少次日反馈时，教练可请你补充。</template>
      </p>
      <p v-else>四时点反馈已保存。</p>
      <p v-if="!coach && !task.can_submit">可查看这张训练卡的历史记录。当前提交需教练确认权限。</p>
      <p v-if="timeError" class="delivery-follow-up" role="alert">{{ timeError }}</p>

      <div class="delivery-phases">
        <section v-for="phase in phases" :key="phase.code" class="delivery-phase">
          <h5>{{ phase.label }} · {{ phase.code }}</h5>
          <dl v-if="saved[phase.code]" class="delivery-values">
            <dt>实际发生</dt>
            <dd>{{ displayTime(saved[phase.code]!.occurred_at) }}</dd>
            <dt>保存回执</dt>
            <dd>{{ displayTime(saved[phase.code]!.submitted_at) }}，第 {{ saved[phase.code]!.revision }} 次记录</dd>
            <dt>反馈</dt>
            <dd class="delivery-preserve">{{ saved[phase.code]!.notes }}</dd>
          </dl>
          <p v-else>待填写</p>

          <form v-if="!coach && task.can_submit" class="delivery-form" @submit.prevent="submitFeedback(phase.code)">
            <fieldset :disabled="busy">
              <label>
                实际发生时间
                <input v-model="drafts[phase.code].time" type="datetime-local" step="1" required />
              </label>
              <label>
                反馈记录
                <textarea v-model="drafts[phase.code].notes" rows="2" maxlength="2000" required />
              </label>
              <button type="submit" :disabled="!drafts[phase.code].time || !drafts[phase.code].notes.trim()">
                {{ saved[phase.code] ? '更新' : '保存' }}{{ phase.label }}反馈
              </button>
            </fieldset>
          </form>
        </section>
      </div>
    </section>

    <section class="delivery-report">
      <h4>教练复核与阶段报告</h4>
      <p class="delivery-follow-up">阶段判定由教练作出。训练营权限在准入与评估中另行办理。</p>
      <template v-if="current">
        <p><strong>{{ reportLabels[current.decision] }}</strong> · 第 {{ current.version }} 版</p>
        <p class="delivery-preserve">{{ current.summary }}</p>
        <p v-if="current.feedback.length" class="delivery-follow-up">反馈依据 {{ reportEvidence(current.feedback) }}</p>
        <time :datetime="current.created_at">{{ displayTime(current.created_at) }}</time>
      </template>
      <p v-else-if="past.length && task.can_submit">反馈已有更新，等待教练重新复核。</p>
      <p v-else-if="past.length">当前训练权限未开放。历史报告仍可查看。</p>
      <p v-else>待教练复核。</p>

      <details v-if="past.length">
        <summary>查看历史报告</summary>
        <div v-for="report in past" :key="report.version" class="delivery-past">
          <p>第 {{ report.version }} 版 · {{ reportLabels[report.decision] }} · {{ displayTime(report.created_at) }}</p>
          <p class="delivery-preserve">{{ report.summary }}</p>
          <p v-if="report.feedback.length" class="delivery-follow-up">反馈依据 {{ reportEvidence(report.feedback) }}</p>
        </div>
      </details>

      <form v-if="coach && task.can_review" class="delivery-form" @submit.prevent="submitReport">
        <fieldset :disabled="busy">
          <label>
            复核决定
            <select v-model="decision">
              <option disabled value="">请选择阶段判定</option>
              <option value="PASS" :disabled="missing.length > 0">通过（PASS）</option>
              <option value="HOLD">暂缓（HOLD）</option>
              <option value="REGRESS" :disabled="missing.length > 0">退阶（REGRESS）</option>
              <option value="STOP">停止（STOP）</option>
            </select>
          </label>
          <p v-if="missing.length" class="delivery-follow-up">四时点反馈齐全后可判定通过或退阶。需要补充时可选暂缓，并写明需补内容。</p>
          <label>
            判断依据和给学员的下一步
            <textarea v-model="summary" rows="3" maxlength="2000" required />
          </label>
          <button type="submit" :disabled="!decision || !summary.trim() || (needsFullFeedback(decision) && missing.length > 0)">
            保存并回传阶段报告
          </button>
        </fieldset>
      </form>
    </section>
  </article>
</template>

<style scoped>
.delivery-task {
  display: grid;
  gap: 16px;
  padding: 16px;
  border: 1px solid var(--delivery-border);
  border-radius: 12px;
}

.delivery-task h3, .delivery-task h4, .delivery-task h5, .delivery-task p {
  margin: 0;
  color: inherit;
}

.delivery-task h3 { font-size: 1.125rem; }
.delivery-task h4 { margin-bottom: 8px; font-size: 1rem; }
.delivery-task h5 { font-size: .9375rem; }
.delivery-task-heading, .delivery-report { display: grid; gap: 7px; }
.delivery-task-heading p, .delivery-task time { font-size: .875rem; }
.delivery-follow-up { font-size: .875rem; }
.delivery-phases {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 10px;
}
.delivery-phase { padding: 12px; border: 1px solid var(--delivery-border); border-radius: 8px; }
.delivery-values { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 3px 10px; font-size: .875rem; }
.delivery-values dd { margin: 0; overflow-wrap: anywhere; }
.delivery-preserve { white-space: pre-wrap; overflow-wrap: anywhere; }
.delivery-form, .delivery-ask { margin-top: 8px; }
.delivery-past { margin-top: 5px; padding: 8px; border-left: 2px solid var(--delivery-border); }

@media (max-width: 700px) {
  .delivery-phases { grid-template-columns: minmax(0, 1fr); }
}
</style>
