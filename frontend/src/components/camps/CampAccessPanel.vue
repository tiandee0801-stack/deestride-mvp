<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { readApiError } from '@/api/users'
import { campNames } from './campPreview'
import {
  applyForCamp,
  decideCampAccess,
  getCampAccess,
  submitScreening,
  type Camp,
  type CampAccess,
  type CampDecision,
  type CampState,
  type UpgradeCamp
} from '@/api/camps'

const props = defineProps<{ learnerId?: number }>()
const coach = computed(() => props.learnerId !== undefined)
const access = ref<CampAccess>()
const loading = ref(true)
const submitting = ref(false)
const notice = ref('')
const error = ref('')

const clearance = ref<'yes' | 'no' | ''>('')
const restrictions = ref('')
const goal = ref('')
const decisionForm = ref<{ camp: Camp; decision: CampDecision }>()
const reason = ref('')
const attest = ref(false)

const stateLabels: Record<CampState, string> = {
  locked: '未开放',
  available: '待确认',
  requested: '待教练评估',
  passed: '已通过',
  active: '已开通',
  revoked: '已撤回',
  declined: '未开通'
}
const decisionLabels: Record<CampDecision, string> = {
  grant: '通过',
  decline: '不通过',
  revoke: '撤回'
}
const actionLabels: Record<string, string> = {
  screening_cleared: '学员提交训练许可',
  screening_not_cleared: '学员注明暂无训练许可',
  screening_withdrawn: '训练许可已撤回',
  foundation_revoked: '基础营通过资格已撤回',
  apply: '学员提交申请',
  grant: '教练批准',
  decline: '教练未批准',
  revoke: '教练撤回'
}
const canAttest = computed(() =>
  decisionForm.value?.camp === 'foundation' &&
  decisionForm.value.decision === 'grant' &&
  access.value?.dossier?.training_clearance == null
)

function campStateLabel(camp: Camp, state: CampState) {
  if (!coach.value && state === 'locked') return '训练待解锁'
  if (camp !== 'foundation' && state === 'available') return '可申请'
  return stateLabels[state] ?? '状态未知'
}

function displayDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN')
}

function fillScreening() {
  const dossier = access.value?.dossier
  clearance.value = dossier && dossier.training_clearance != null
    ? (dossier.training_clearance ? 'yes' : 'no')
    : ''
  restrictions.value = dossier?.restrictions ?? ''
  goal.value = dossier?.goal ?? ''
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    access.value = await getCampAccess(props.learnerId)
    fillScreening()
  } catch (e) {
    error.value = readApiError(e, '训练营资料暂时无法加载，请稍后重试')
  } finally {
    loading.value = false
  }
}

async function update(action: () => Promise<CampAccess>, message: string) {
  if (submitting.value) return false
  submitting.value = true
  notice.value = ''
  error.value = ''
  try {
    access.value = await action()
    notice.value = message
    return true
  } catch (e) {
    error.value = readApiError(e, '保存未完成，请稍后重试')
    return false
  } finally {
    submitting.value = false
  }
}

async function saveScreening() {
  if (!clearance.value) return
  const updated = await update(() => submitScreening({
    training_clearance: clearance.value === 'yes',
    restrictions: restrictions.value.trim() || undefined,
    goal: goal.value.trim() || undefined
  }), '筛查资料已保存')
  if (updated) fillScreening()
}

function apply(camp: UpgradeCamp) {
  return update(() => applyForCamp(camp), '已提交申请，请等待教练评估')
}

function allowedDecisions(camp: Camp, state: CampState): CampDecision[] {
  if (state === 'locked') return []
  if (camp === 'foundation') {
    if (state === 'passed') return ['revoke']
    const decisions: CampDecision[] = []
    if (access.value?.dossier?.training_clearance !== false) decisions.push('grant')
    if (state === 'available') decisions.push('decline')
    return decisions
  }
  if (state === 'active') return ['revoke']
  if (state === 'requested') return ['grant', 'decline']
  return camp === 'rebuild' ? ['grant'] : []
}

function startDecision(camp: Camp, decision: CampDecision) {
  decisionForm.value = { camp, decision }
  reason.value = ''
  attest.value = false
  error.value = ''
  notice.value = ''
}

async function saveDecision() {
  const learnerId = props.learnerId
  const form = decisionForm.value
  if (learnerId === undefined || !form || !reason.value.trim()) return
  if (canAttest.value && !attest.value) return

  const updated = await update(() => decideCampAccess(learnerId, form.camp, {
    decision: form.decision,
    reason: reason.value.trim(),
    attest_screening: canAttest.value && attest.value
  }), '教练决定已记录，学员可查看最新结果')
  if (updated) decisionForm.value = undefined
}

onMounted(load)
</script>

<template>
  <section class="camp-panel" :class="{ 'camp-panel-coach': coach }" aria-label="训练营准入">
    <h2>{{ coach ? '训练营准入与评估' : '我的训练营' }}</h2>
    <p v-if="loading" role="status">正在加载训练营资料…</p>
    <p v-if="error" class="camp-error" role="alert">{{ error }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <button v-if="!loading && !access" type="button" @click="load">重新加载</button>
    <template v-if="!loading && access">
      <section v-if="coach" class="camp-screening">
        <h3>入营筛查</h3>
        <template v-if="access.dossier">
          <dl>
            <dt>已获得相应训练许可</dt>
            <dd>{{ access.dossier.training_clearance === null ? '待确认' : (access.dossier.training_clearance ? '是' : '否') }}</dd>
            <dt>已知限制</dt>
            <dd>{{ access.dossier.restrictions || '学员未填写' }}</dd>
            <dt>训练目标</dt>
            <dd>{{ access.dossier.goal || '学员未填写' }}</dd>
          </dl>
        </template>
        <p v-else>学员尚未提交筛查资料。</p>
      </section>
      <form v-else class="camp-screening" @submit.prevent="saveScreening">
        <fieldset :disabled="submitting">
          <legend>入营筛查</legend>
          <label for="camp-clearance">是否已获得相应训练许可？</label>
          <select id="camp-clearance" v-model="clearance" required>
            <option disabled value="">请选择</option>
            <option value="yes">已获得</option>
            <option value="no">尚未获得或不确定</option>
          </select>
          <label for="camp-restrictions">医生建议及训练限制（选填）</label>
          <textarea id="camp-restrictions" v-model="restrictions" maxlength="1000" rows="2" />
          <label for="camp-goal">目前的训练目标（选填）</label>
          <input id="camp-goal" v-model="goal" maxlength="500" />
          <button type="submit" :disabled="!clearance">保存筛查资料</button>
        </fieldset>
      </form>
      <p v-if="!coach && access.camps.some(item => item.camp === 'foundation' && item.state !== 'passed')" class="camp-unlock-note">
        基础营经教练确认通过后，可申请进阶营。
      </p>
      <ul class="camp-list">
        <li v-for="item in access.camps" :key="item.camp">
          <div>
            <h3>{{ campNames[item.camp] }}</h3>
            <p>{{ campStateLabel(item.camp, item.state) }}</p>
            <p v-if="!coach && item.camp === 'foundation'" class="camp-unlock-note">
              所有学员都从这里开始。依据筛查结果学习或进行获准的训练。
            </p>
          </div>
          <div v-if="coach" class="camp-actions">
            <button
              v-for="decision in allowedDecisions(item.camp, item.state)"
              :key="decision"
              type="button"
              :aria-label="`${decisionLabels[decision]}${campNames[item.camp]}`"
              :disabled="submitting"
              @click="startDecision(item.camp, decision)"
            >
              {{ decisionLabels[decision] }}
            </button>
          </div>
          <div v-else class="camp-actions">
            <router-link
              :to="{ name: 'camp-preview', query: { camp: item.camp, from: 'camps' } }"
              class="camp-preview-link"
              :aria-label="`查看${campNames[item.camp]}的课程与训练`"
            >
              看课程与训练
            </router-link>
            <button
              v-if="item.camp !== 'foundation' && ['available', 'declined', 'revoked'].includes(item.state)"
              type="button"
              :aria-label="`申请${campNames[item.camp]}`"
              :disabled="submitting"
              @click="apply(item.camp)"
            >
              申请
            </button>
          </div>
        </li>
      </ul>
      <form v-if="decisionForm" class="camp-decision" @submit.prevent="saveDecision">
        <fieldset :disabled="submitting">
          <legend>{{ decisionLabels[decisionForm.decision] }} · {{ campNames[decisionForm.camp] }}</legend>
          <label for="camp-decision-reason">判断依据与说明</label>
          <textarea id="camp-decision-reason" v-model="reason" required maxlength="1000" rows="3" />
          <label v-if="canAttest" class="camp-check">
            <input v-model="attest" type="checkbox" required />
            我已核实学员的训练许可与限制。
          </label>
          <div class="camp-actions">
            <button type="submit" :disabled="!reason.trim() || (canAttest && !attest)">记录决定</button>
            <button type="button" @click="decisionForm = undefined">取消</button>
          </div>
        </fieldset>
      </form>
      <details v-if="access.history.length">
        <summary>查看申请与评估记录</summary>
        <ul class="camp-history">
          <li v-for="(event, index) in access.history" :key="index">
            <strong>{{ campNames[event.camp] }} · {{ actionLabels[event.action] ?? '状态更新' }}</strong>
            <p v-if="event.reason">{{ event.reason }}</p>
            <time :datetime="event.created_at">{{ displayDate(event.created_at) }}</time>
          </li>
        </ul>
      </details>
    </template>
  </section>
</template>

<style scoped>
.camp-panel {
  --camp-border: rgba(91, 103, 115, 0.35);
  --camp-surface: #fff;
  --camp-control: #f8fafc;
  --camp-text: #192329;
  --camp-error: #9c2436;
  display: grid;
  gap: 16px;
  padding: clamp(16px, 3vw, 24px);
  color: var(--camp-text);
  background: var(--camp-surface);
  border: 1px solid var(--camp-border);
  border-radius: 16px;
}

.camp-panel-coach {
  --camp-border: rgba(148, 163, 184, 0.35);
  --camp-surface: #111827;
  --camp-control: #1e293b;
  --camp-text: #e2e8f0;
  --camp-error: #fda4af;
  margin-bottom: 18px;
}

.camp-panel h2, .camp-panel h3, .camp-panel p { margin: 0; color: inherit; }
.camp-panel h2 { font-size: 1.25rem; }
.camp-panel h3 { font-size: 1rem; }
.camp-panel legend { margin-bottom: 8px; font-weight: 700; }
.camp-panel fieldset { display: grid; gap: 8px; border: 0; padding: 0; margin: 0; min-inline-size: 0; }
.camp-panel input, .camp-panel select, .camp-panel textarea, .camp-panel button {
  max-width: 100%;
  padding: 6px 10px;
  border: 1px solid var(--camp-border);
  border-radius: 6px;
  background: var(--camp-control);
  color: inherit;
  font: inherit;
}
.camp-panel button { min-height: 40px; justify-self: start; cursor: pointer; }
.camp-panel button:disabled { opacity: .55; cursor: default; }
.camp-panel ul { margin: 0; padding: 0; list-style: none; }
.camp-panel li { margin-block: 8px; overflow-wrap: anywhere; }
.camp-list li { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--camp-border); }
.camp-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.camp-preview-link {
  display: inline-flex;
  min-height: 40px;
  align-items: center;
  color: inherit;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 3px;
}
.camp-screening dl { display: grid; grid-template-columns: minmax(0, auto) minmax(0, 1fr); gap: 4px 12px; margin-bottom: 0; }
.camp-screening dd { margin: 0; overflow-wrap: anywhere; }
.camp-check { display: flex; align-items: center; gap: 8px; }
.camp-unlock-note { font-size: .875rem; line-height: 1.5; }
.camp-panel .camp-error { color: var(--camp-error); }
</style>
