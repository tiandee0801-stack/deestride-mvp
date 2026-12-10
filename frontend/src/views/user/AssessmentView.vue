<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight } from 'lucide-vue-next'
import PainSlider from '@/components/form/PainSlider.vue'
import ChipRadioGroup from '@/components/form/ChipRadioGroup.vue'
import DatePicker from '@/components/form/DatePicker.vue'
import RiskAlert from '@/components/common/RiskAlert.vue'
import StageTag from '@/components/common/StageTag.vue'
import { mockCreateAssessment } from '@/api/mock'
import { createAssessment } from '@/api/assessments'
import { useAuthStore } from '@/stores/auth'
import { requireUserId } from '@/utils/authUser'

const router = useRouter()
const authStore = useAuthStore()

const currentStep = ref(1)
const loading = ref(false)
const showResult = ref(false)
const resultStage = ref<'protect' | 'recover' | 'strengthen' | 'return'>('recover')
const resultRiskLevel = ref<'high' | 'medium' | 'low'>('low')

const stepLabels = ['基础信息', '功能评估', '就医与目标']

const currentStepLabel = computed(() => stepLabels[currentStep.value - 1] ?? '')

// Step 1: Basic Info
const injuryDate = ref('')
const injuryCause = ref('')
const painScore = ref(5)
const hasSwelling = ref('')

// Step 2: Function Assessment
const walkPain = ref('')
const canJog = ref('')
const canSingleStand = ref('')
const canSingleHeel = ref('')
const canJump = ref('')
const hasInstability = ref('')

// Step 3: Medical & Goals
const hasSeenDoctor = ref('')
const doctorRestricted = ref('')
const targetSport = ref('')
const mainConcern = ref('')

const yesNoOptions = [
  { value: 'yes', label: '是' },
  { value: 'no', label: '否' }
]

const swellingOptions = [
  { value: 'none', label: '无肿胀' },
  { value: 'slight', label: '轻微' },
  { value: 'obvious', label: '明显' }
]

const instabilityOptions = [
  { value: 'none', label: '无' },
  { value: 'slight', label: '轻微' },
  { value: 'obvious', label: '明显' }
]

const sportOptions = [
  { value: '篮球', label: '篮球' },
  { value: '跑步', label: '跑步' },
  { value: '足球', label: '足球' },
  { value: '其他', label: '其他' }
]

const riskMessage = computed(() => {
  if (painScore.value >= 8) return '疼痛评分较高，提交后将通知教练'
  if (doctorRestricted.value === 'yes') return '医生限制运动，建议遵医嘱'
  return ''
})

const riskLevel = computed(() => {
  if (painScore.value >= 8 || doctorRestricted.value === 'yes') return 'high'
  if (hasSwelling.value === 'obvious' && painScore.value >= 6) return 'medium'
  return 'low'
})

const stageDescriptions: Record<string, string> = {
  protect: '保护期以休息和消肿为主，避免负重活动。建议：冰敷、抬高患肢、轻柔活动度练习。',
  recover: '恢复期逐步恢复关节活动度和基础力量。建议：单脚站立、提踵练习、平衡训练。',
  strengthen: '强化期提升本体感觉和运动能力。建议：跳跃练习、敏捷训练、专项动作模拟。',
  return: '重返期进行专项训练，准备重返运动。建议：逐步增加运动强度，监控疼痛反应。'
}

function nextStep() {
  if (currentStep.value < 3) {
    currentStep.value++
  }
}

function prevStep() {
  if (currentStep.value > 1) {
    currentStep.value--
  }
}

function buildAssessmentResultSummary(params: {
  suggestedStage: string
  riskLevel: string
  painScore: number
  mainConcern: string
  targetSport: string
  injuryCause: string
}): string {
  return [
    `推荐阶段：${params.suggestedStage}`,
    `风险等级：${params.riskLevel}`,
    `疼痛评分：${params.painScore}/10`,
    `主要问题：${params.mainConcern || '—'}`,
    `目标运动：${params.targetSport || '—'}`,
    `受伤原因：${(params.injuryCause || '—').slice(0, 120)}`
  ].join('；')
}

async function handleSubmit() {
  loading.value = true
  try {
    const result = await mockCreateAssessment({
      injuryDate: injuryDate.value,
      injuryCause: injuryCause.value,
      painScore: painScore.value,
      hasSwelling: hasSwelling.value === 'obvious' || hasSwelling.value === 'slight',
      walkPain: walkPain.value === 'yes',
      canJog: canJog.value === 'yes',
      canSingleStand: canSingleStand.value === 'yes',
      canSingleHeel: canSingleHeel.value === 'yes',
      canJump: canJump.value === 'yes',
      hasInstability: hasInstability.value === 'obvious' || hasInstability.value === 'slight',
      hasSeenDoctor: hasSeenDoctor.value === 'yes',
      doctorRestricted: doctorRestricted.value === 'yes',
      targetSport: targetSport.value,
      mainConcern: mainConcern.value
    })

    resultStage.value = result.suggestedStage
    resultRiskLevel.value = result.riskLevel
    showResult.value = true

    const userId = requireUserId(authStore.user, '请先登录后再提交自测')

    try {
      const riskFlag = result.riskLevel === 'high' || result.riskLevel === 'medium'
      await createAssessment({
        user_id: userId,
        assessment_type: 'ankle_full_v1',
        score: result.painScore ?? painScore.value,
        result_summary: buildAssessmentResultSummary({
          suggestedStage: result.suggestedStage,
          riskLevel: result.riskLevel,
          painScore: result.painScore ?? painScore.value,
          mainConcern: mainConcern.value,
          targetSport: targetSport.value,
          injuryCause: injuryCause.value
        }),
        risk_flag: riskFlag
      })
    } catch (apiErr) {
      console.error('[AssessmentView] createAssessment failed', apiErr)
    }
  } finally {
    loading.value = false
  }
}

function goToDashboard() {
  router.push('/')
}
</script>

<template>
  <div class="assessment-page">
    <div class="asa-shell">
      <!-- Brand Hero：与首页/打卡同一套训练营语境 -->
      <section class="asa-hero" aria-labelledby="asa-hero-title">
        <div class="asa-hero-bg" aria-hidden="true" />
        <div class="asa-hero-spot" aria-hidden="true" />

        <div class="asa-hero-inner">
          <div class="asa-hero-copy">
            <span class="asa-hero-en">ASSESSMENT · 阶段建档</span>
            <h1 id="asa-hero-title" class="asa-hero-title">
              自测评估
            </h1>
            <p class="asa-hero-sub">
              了解当前状态，安排更合适的训练节奏
            </p>
          </div>
          <div class="asa-hero-side" aria-hidden="true">
            <div class="asa-hero-lime" />
            <div class="asa-hero-hud">
              <span class="asa-hero-hud-en">REHAB</span>
              <span class="asa-hero-hud-num">0{{ showResult ? 3 : currentStep }}</span>
              <span class="asa-hero-hud-of">/ 03</span>
            </div>
          </div>
        </div>
      </section>

      <!-- 结果态 -->
      <template v-if="showResult">
        <div class="asa-result-stack">
          <div class="asa-result-card">
            <div class="asa-result-ribbon" aria-hidden="true" />
            <p class="asa-result-kicker">SELF-TEST · RESULT</p>
            <h2 class="asa-result-title">你的建议阶段</h2>
            <div class="asa-result-stage">
              <StageTag :stage="resultStage" />
            </div>
            <p class="asa-result-desc">{{ stageDescriptions[resultStage] }}</p>

            <RiskAlert
              v-if="resultRiskLevel === 'high'"
              level="high"
              message="已创建工单，教练将尽快查看"
              class="mt-lg asa-risk-slot"
            />
          </div>

          <button
            type="button"
            class="asa-btn asa-btn--primary asa-btn--block asa-btn--arrow"
            @click="goToDashboard"
          >
            <span>开始训练</span>
            <span class="asa-btn-arrow" aria-hidden="true">
              <ArrowRight :size="20" stroke-width="2.25" />
            </span>
          </button>
        </div>
      </template>

      <!-- 表单态 -->
      <template v-else>
        <section class="asa-flow-card" aria-label="康复自测流程">
          <div class="asa-flow-top">
            <div class="asa-flow-meta">
              <p class="asa-flow-step-big">
                第 <em>{{ currentStep }}</em> 步
              </p>
              <p class="asa-flow-step-small">共 3 步</p>
            </div>
            <div class="asa-flow-current">
              <span class="asa-flow-current-label">当前步骤</span>
              <span class="asa-flow-current-name">{{ currentStepLabel }}</span>
            </div>
          </div>

          <div class="asa-flow-bar" aria-hidden="true">
            <div
              class="asa-flow-bar-fill"
              :style="{ width: (currentStep / 3) * 100 + '%' }"
            />
          </div>

          <ol class="asa-flow-nodes">
            <li
              v-for="(label, idx) in stepLabels"
              :key="label"
              class="asa-flow-node"
              :class="{
                'is-active': currentStep === idx + 1,
                'is-done': currentStep > idx + 1
              }"
            >
              <span class="asa-flow-node-ring">
                <span class="asa-flow-node-num">{{ idx + 1 }}</span>
              </span>
              <span class="asa-flow-node-label">{{ label }}</span>
            </li>
          </ol>
        </section>

        <!-- Step 1 -->
        <article v-if="currentStep === 1" class="asa-form-card">
          <p class="asa-card-lead">
            先记录受伤时间和疼痛情况，方便后续安排训练节奏。
          </p>
          <header class="asa-card-head">
            <span class="asa-card-accent" aria-hidden="true" />
            <h2 class="asa-card-title">受伤基础信息</h2>
          </header>

          <div class="asa-field">
            <label class="asa-label">受伤时间</label>
            <div class="asa-dp-wrap">
              <DatePicker v-model="injuryDate" placeholder="选择受伤日期" />
            </div>
          </div>

          <div class="asa-field">
            <label class="asa-label">受伤原因</label>
            <input
              v-model="injuryCause"
              type="text"
              class="asa-input"
              placeholder="例如：打篮球时扭伤"
            />
          </div>

          <div class="asa-field">
            <label class="asa-label">当前疼痛评分</label>
            <div class="asa-pain-panel">
              <div class="asa-pain-panel-top">
                <span class="asa-pain-badge">PAIN · 0 — 10</span>
                <span class="asa-pain-hint">滑动标尺记录今日疼痛强度</span>
              </div>
              <PainSlider v-model="painScore" :show-labels="true" />
            </div>
          </div>

          <div class="asa-field asa-field--last">
            <label class="asa-label">是否仍有肿胀</label>
            <ChipRadioGroup v-model="hasSwelling" :options="swellingOptions" />
          </div>
        </article>

        <!-- Step 2 -->
        <article v-if="currentStep === 2" class="asa-form-card">
          <p class="asa-card-lead">
            以下问题用于了解你目前的运动能力边界，请按真实情况选择。
          </p>
          <header class="asa-card-head">
            <span class="asa-card-accent" aria-hidden="true" />
            <h2 class="asa-card-title">功能评估</h2>
          </header>

          <div class="asa-field">
            <label class="asa-label">走路是否疼痛</label>
            <ChipRadioGroup v-model="walkPain" :options="yesNoOptions" />
          </div>
          <div class="asa-field">
            <label class="asa-label">是否能慢跑</label>
            <ChipRadioGroup v-model="canJog" :options="yesNoOptions" />
          </div>
          <div class="asa-field">
            <label class="asa-label">是否能单脚站立</label>
            <ChipRadioGroup v-model="canSingleStand" :options="yesNoOptions" />
          </div>
          <div class="asa-field">
            <label class="asa-label">是否能单脚提踵</label>
            <ChipRadioGroup v-model="canSingleHeel" :options="yesNoOptions" />
          </div>
          <div class="asa-field">
            <label class="asa-label">是否能跳跃</label>
            <ChipRadioGroup v-model="canJump" :options="yesNoOptions" />
          </div>
          <div class="asa-field asa-field--last">
            <label class="asa-label">是否有不稳感</label>
            <ChipRadioGroup v-model="hasInstability" :options="instabilityOptions" />
          </div>
        </article>

        <!-- Step 3 -->
        <article v-if="currentStep === 3" class="asa-form-card">
          <p class="asa-card-lead">
            最后一步：就医信息与目标运动，用于团队评估风险并匹配训练方案。
          </p>
          <header class="asa-card-head">
            <span class="asa-card-accent" aria-hidden="true" />
            <h2 class="asa-card-title">就医与目标</h2>
          </header>

          <div class="asa-field">
            <label class="asa-label">是否已就医</label>
            <ChipRadioGroup v-model="hasSeenDoctor" :options="yesNoOptions" />
          </div>
          <div class="asa-field">
            <label class="asa-label">医生是否限制运动</label>
            <ChipRadioGroup v-model="doctorRestricted" :options="yesNoOptions" />
            <p
              v-if="doctorRestricted === 'yes'"
              class="asa-hint asa-hint--warn"
            >
              建议遵医嘱，训练前请咨询医生
            </p>
          </div>
          <div class="asa-field">
            <label class="asa-label">目标运动项目</label>
            <ChipRadioGroup v-model="targetSport" :options="sportOptions" />
          </div>
          <div class="asa-field asa-field--last">
            <label class="asa-label">当前最担心的问题</label>
            <textarea
              v-model="mainConcern"
              class="asa-input asa-textarea"
              placeholder="例如：担心再次扭伤、不知道什么时候能恢复运动"
            />
          </div>

          <RiskAlert
            v-if="riskMessage"
            :level="riskLevel"
            :message="riskMessage"
            class="mt-lg asa-risk-slot"
          />
        </article>

        <div class="asa-actions">
          <button
            v-if="currentStep > 1"
            type="button"
            class="asa-btn asa-btn--ghost"
            @click="prevStep"
          >
            上一步
          </button>
          <button
            v-if="currentStep < 3"
            type="button"
            class="asa-btn asa-btn--primary asa-btn--arrow asa-actions-primary"
            @click="nextStep"
          >
            <span>下一步</span>
            <span class="asa-btn-arrow" aria-hidden="true">
              <ArrowRight :size="20" stroke-width="2.25" />
            </span>
          </button>
          <button
            v-else
            type="button"
            class="asa-btn asa-btn--primary asa-btn--arrow asa-actions-primary"
            :disabled="loading"
            @click="handleSubmit"
          >
            <span>{{ loading ? '提交中…' : '提交' }}</span>
            <span class="asa-btn-arrow" aria-hidden="true">
              <ArrowRight :size="20" stroke-width="2.25" />
            </span>
          </button>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.assessment-page {
  width: 100%;
  max-width: 100%;
  overflow-x: hidden;
  box-sizing: border-box;
  min-height: 100%;
  background-color: #070a07;
  background-image: radial-gradient(
      120% 70% at 50% -15%,
      rgba(22, 101, 52, 0.22) 0%,
      transparent 52%
    ),
    radial-gradient(
      90% 55% at 100% 40%,
      rgba(193, 242, 77, 0.06) 0%,
      transparent 45%
    ),
    radial-gradient(
      70% 50% at 0% 80%,
      rgba(15, 118, 110, 0.12) 0%,
      transparent 50%
    ),
    linear-gradient(180deg, #0b100b 0%, #070a07 42%, #10150f 100%);
}

.asa-shell {
  width: 100%;
  max-width: min(920px, 100%);
  margin: 0 auto;
  padding: clamp(16px, 2.4vw, 28px) clamp(14px, 2.8vw, 28px)
    clamp(32px, 5vw, 56px);
  box-sizing: border-box;
}

/* —— Hero：黑绿品牌头图（与首页/打卡气质对齐） —— */
.asa-hero {
  position: relative;
  overflow: hidden;
  border-radius: 26px;
  margin-bottom: clamp(18px, 2.8vw, 26px);
  padding: clamp(22px, 3.6vw, 36px) clamp(18px, 3vw, 32px);
  color: var(--color-white-cloud, #f4f4f0);
  box-shadow: 0 28px 60px -24px rgba(0, 0, 0, 0.75),
    0 0 0 1px rgba(193, 242, 77, 0.18),
    0 0 48px -20px rgba(193, 242, 77, 0.12);
}

.asa-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(
    155deg,
    #0a0f0a 0%,
    #0f1611 38%,
    #050805 100%
  );
}

.asa-hero-spot {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(
      75% 60% at 92% 8%,
      rgba(193, 242, 77, 0.16),
      transparent 55%
    ),
    radial-gradient(
      60% 45% at 8% 100%,
      rgba(15, 118, 110, 0.18),
      transparent 55%
    );
  pointer-events: none;
}

/* 背景大字水印：非交互、非分页 */
.asa-hero::after {
  content: 'ASSESSMENT';
  position: absolute;
  right: -4%;
  bottom: -8%;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: clamp(56px, 14vw, 104px);
  font-weight: 900;
  letter-spacing: -0.04em;
  line-height: 1;
  color: transparent;
  -webkit-text-stroke: 1px rgba(255, 255, 255, 0.05);
  pointer-events: none;
  user-select: none;
  z-index: 0;
}

.asa-hero-inner {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: clamp(16px, 3vw, 32px);
}

.asa-hero-copy {
  flex: 1;
  min-width: 0;
}

.asa-hero-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: rgba(167, 211, 167, 0.55);
  margin-bottom: 10px;
}

.asa-hero-title {
  margin: 0 0 12px;
  font-family: var(--font-cn-display);
  font-size: clamp(34px, 6.2vw, 52px);
  font-weight: 900;
  letter-spacing: -0.035em;
  line-height: 1.02;
  color: var(--color-sport-lime, #c1f24d);
  text-shadow: 0 0 42px rgba(193, 242, 77, 0.35),
    0 2px 0 rgba(0, 0, 0, 0.35);
}

.asa-hero-sub {
  margin: 0;
  max-width: 28em;
  font-family: var(--font-cn-display);
  font-size: clamp(14px, 1.45vw, 17px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(220, 231, 210, 0.88);
}

.asa-hero-side {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.asa-hero-lime {
  width: 5px;
  align-self: stretch;
  min-height: 72px;
  border-radius: 999px;
  background: linear-gradient(
    180deg,
    var(--color-sport-lime),
    var(--color-sport-teal, #0d9488)
  );
  box-shadow: 0 0 20px rgba(193, 242, 77, 0.55);
}

.asa-hero-hud {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  padding: 12px 16px 18px;
  border-radius: 16px;
  background: rgba(8, 12, 10, 0.55);
  border: 1px solid rgba(193, 242, 77, 0.22);
  backdrop-filter: blur(12px);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

/* 细线装饰：无分页语义 */
.asa-hero-hud::after {
  content: '';
  position: absolute;
  left: 14px;
  right: 14px;
  bottom: 8px;
  height: 1px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(193, 242, 77, 0.35) 30%,
    rgba(193, 242, 77, 0.55) 50%,
    rgba(193, 242, 77, 0.35) 70%,
    transparent
  );
  pointer-events: none;
}

.asa-hero-hud-en {
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 0.28em;
  color: rgba(193, 242, 77, 0.55);
}

.asa-hero-hud-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 28px;
  font-weight: 900;
  letter-spacing: -0.04em;
  color: var(--color-white-cloud, #f4f4f0);
  line-height: 1;
  text-shadow: 0 0 20px rgba(193, 242, 77, 0.25);
}

.asa-hero-hud-of {
  font-size: 11px;
  font-weight: 700;
  color: rgba(200, 220, 190, 0.55);
}

/* —— 流程卡 —— */
.asa-flow-card {
  border-radius: 26px;
  margin-bottom: clamp(16px, 2.4vw, 22px);
  padding: clamp(18px, 2.6vw, 26px) clamp(16px, 2.4vw, 24px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 24px 56px -22px rgba(0, 0, 0, 0.55),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  backdrop-filter: blur(12px);
}

.asa-flow-top {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px 20px;
  margin-bottom: 16px;
}

.asa-flow-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.asa-flow-step-big {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(20px, 2.6vw, 24px);
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #14532d;
}

.asa-flow-step-big em {
  font-style: normal;
  color: var(--color-sport-lime);
  text-shadow: 0 0 18px rgba(193, 242, 77, 0.45);
}

.asa-flow-step-small {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: rgba(22, 101, 52, 0.55);
}

.asa-flow-current {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  text-align: right;
}

.asa-flow-current-label {
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.45);
}

.asa-flow-current-name {
  display: inline-flex;
  align-items: center;
  min-height: 40px;
  padding: 0 18px;
  border-radius: 999px;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 800;
  color: #14532d;
  background: linear-gradient(
    135deg,
    rgba(236, 253, 232, 0.95),
    rgba(220, 252, 231, 0.85)
  );
  border: 1px solid rgba(193, 242, 77, 0.45);
  box-shadow: 0 6px 16px -8px rgba(22, 101, 52, 0.25);
}

.asa-flow-bar {
  height: 10px;
  border-radius: 999px;
  background: rgba(22, 101, 52, 0.1);
  overflow: hidden;
  margin-bottom: 18px;
}

.asa-flow-bar-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(
    90deg,
    var(--color-sport-teal, #0f7669) 0%,
    var(--color-sport-lime) 100%
  );
  transition: width 0.4s cubic-bezier(0.22, 1, 0.36, 1);
}

.asa-flow-nodes {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  list-style: none;
  margin: 0;
  padding: 0;
  gap: 8px;
  position: relative;
}

.asa-flow-nodes::before {
  content: '';
  position: absolute;
  left: 12%;
  right: 12%;
  top: 18px;
  height: 3px;
  border-radius: 999px;
  background: rgba(22, 101, 52, 0.1);
  z-index: 0;
}

.asa-flow-node {
  position: relative;
  z-index: 1;
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
}

.asa-flow-node-ring {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.95);
  border: 2px solid rgba(22, 101, 52, 0.15);
  box-shadow: 0 4px 12px -6px rgba(0, 0, 0, 0.12);
  transition: border-color 0.22s ease, box-shadow 0.22s ease, transform 0.22s ease;
}

.asa-flow-node-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 14px;
  font-weight: 900;
  color: rgba(22, 101, 52, 0.35);
}

.asa-flow-node-label {
  font-size: 11px;
  font-weight: 700;
  color: rgba(22, 101, 52, 0.42);
  line-height: 1.25;
  word-break: break-word;
  padding: 0 2px;
}

.asa-flow-node.is-active .asa-flow-node-ring {
  border-color: var(--color-sport-lime);
  box-shadow: 0 0 0 4px rgba(193, 242, 77, 0.35),
    0 10px 22px -12px rgba(22, 101, 52, 0.35);
  transform: scale(1.06);
}

.asa-flow-node.is-active .asa-flow-node-num {
  color: #14532d;
}

.asa-flow-node.is-active .asa-flow-node-label {
  color: #14532d;
}

.asa-flow-node.is-done .asa-flow-node-ring {
  border-color: #14532d;
  background: linear-gradient(145deg, #14532d, #166534);
}

.asa-flow-node.is-done .asa-flow-node-num {
  color: var(--color-sport-lime);
}

.asa-flow-node.is-done .asa-flow-node-label {
  color: rgba(22, 101, 52, 0.75);
}

/* —— 表单卡 —— */
.asa-form-card {
  border-radius: 26px;
  padding: clamp(20px, 2.8vw, 30px) clamp(16px, 2.6vw, 26px);
  background: rgba(255, 255, 255, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 28px 60px -26px rgba(0, 0, 0, 0.58),
    0 0 0 1px rgba(20, 20, 20, 0.05);
}

.asa-card-lead {
  margin: 0 0 clamp(16px, 2vw, 22px);
  padding: 12px 14px;
  border-radius: 16px;
  font-family: var(--font-cn-display);
  font-size: 14px;
  font-weight: 500;
  line-height: 1.55;
  color: rgba(21, 64, 42, 0.82);
  background: linear-gradient(
    135deg,
    rgba(236, 253, 232, 0.9),
    rgba(240, 253, 250, 0.75)
  );
  border: 1px solid rgba(193, 242, 77, 0.22);
}

.asa-card-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: clamp(20px, 2.6vw, 26px);
}

.asa-card-accent {
  width: 5px;
  height: 28px;
  border-radius: 999px;
  background: linear-gradient(
    180deg,
    var(--color-sport-lime),
    var(--color-sport-teal, #0f7669)
  );
  flex-shrink: 0;
  box-shadow: 0 0 14px rgba(193, 242, 77, 0.45);
}

.asa-card-title {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(19px, 2.2vw, 22px);
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #14532d;
}

.asa-field {
  margin-bottom: clamp(20px, 2.4vw, 26px);
}

.asa-field--last {
  margin-bottom: 0;
}

.asa-label {
  display: block;
  margin-bottom: 8px;
  font-family: var(--font-cn-display);
  font-size: 13px;
  font-weight: 700;
  color: rgba(21, 64, 42, 0.88);
  letter-spacing: -0.01em;
}

.asa-input {
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  padding: 14px 18px;
  border-radius: 18px;
  border: 1.5px solid rgba(22, 101, 52, 0.12);
  background: linear-gradient(
    180deg,
    rgba(236, 253, 232, 0.65) 0%,
    rgba(249, 250, 251, 0.95) 100%
  );
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 500;
  color: var(--color-ink-pure);
  transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
}

.asa-input::placeholder {
  color: rgba(100, 116, 139, 0.75);
}

.asa-input:hover {
  border-color: rgba(22, 101, 52, 0.22);
}

.asa-input:focus {
  outline: none;
  border-color: var(--color-sport-lime);
  box-shadow: 0 0 0 3px rgba(193, 242, 77, 0.38);
  background: #fff;
}

.asa-textarea {
  min-height: 112px;
  resize: vertical;
  line-height: 1.55;
}

/* DatePicker：与 asa-input 对齐，图标区更稳 */
.asa-dp-wrap {
  width: 100%;
  max-width: 100%;
}

.asa-dp-wrap :deep(.date-picker) {
  width: 100%;
  max-width: 100%;
}

.asa-dp-wrap :deep(.date-input) {
  position: relative;
  border-radius: 18px;
  overflow: hidden;
  border: 1.5px solid rgba(22, 101, 52, 0.12);
  background: linear-gradient(
    180deg,
    rgba(236, 253, 232, 0.65) 0%,
    rgba(249, 250, 251, 0.95) 100%
  );
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.asa-dp-wrap :deep(.date-input:focus-within) {
  border-color: var(--color-sport-lime);
  box-shadow: 0 0 0 3px rgba(193, 242, 77, 0.38);
  background: #fff;
}

.asa-dp-wrap :deep(.date-input .form-input) {
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  border: none !important;
  border-radius: 18px !important;
  background: transparent !important;
  box-shadow: none !important;
  padding: 14px 44px 14px 18px !important;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 500;
}

.asa-dp-wrap :deep(.date-icon) {
  right: 16px;
  font-size: 16px;
  opacity: 0.85;
}

/* 疼痛子卡 */
.asa-pain-panel {
  border-radius: 20px;
  padding: 16px 16px 8px;
  background: linear-gradient(
    165deg,
    rgba(236, 253, 232, 0.95) 0%,
    rgba(240, 253, 250, 0.65) 55%,
    rgba(255, 255, 255, 0.9) 100%
  );
  border: 1px solid rgba(193, 242, 77, 0.28);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.65);
}

.asa-pain-panel-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  margin-bottom: 12px;
}

.asa-pain-badge {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.16em;
  color: #166534;
}

.asa-pain-hint {
  font-family: var(--font-cn-display);
  font-size: 12px;
  font-weight: 500;
  color: rgba(21, 64, 42, 0.62);
}

.asa-hint {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.45;
  color: rgba(21, 64, 42, 0.65);
}

.asa-hint--warn {
  color: #b45309;
  font-weight: 600;
}

/* Chips：在表单卡内强化训练营选中态 */
.asa-form-card :deep(.chip-radio-group) {
  gap: 10px;
}

.asa-form-card :deep(.chip-radio) {
  border-radius: 999px;
  min-height: 40px;
  font-family: var(--font-cn-display);
  font-weight: 600;
  border: 1.5px solid rgba(22, 101, 52, 0.12);
  background: rgba(249, 250, 251, 0.9);
  color: rgba(51, 65, 85, 0.9);
}

.asa-form-card :deep(.chip-radio:hover) {
  border-color: rgba(193, 242, 77, 0.55);
  background: rgba(236, 253, 232, 0.5);
}

.asa-form-card :deep(.chip-radio.selected) {
  background: linear-gradient(
    135deg,
    rgba(193, 242, 77, 0.35),
    rgba(167, 243, 208, 0.55)
  );
  border-color: rgba(22, 101, 52, 0.35);
  color: #14532d;
  box-shadow: 0 0 0 1px rgba(193, 242, 77, 0.4);
}

/* —— 按钮 —— */
.asa-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: clamp(22px, 3vw, 32px);
}

.asa-actions-primary {
  margin-left: auto;
}

.asa-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 52px;
  padding: 0 26px;
  border-radius: 999px;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 800;
  letter-spacing: 0.02em;
  border: none;
  cursor: pointer;
  transition: transform 0.22s ease, box-shadow 0.22s ease, background 0.22s ease,
    opacity 0.22s ease;
}

.asa-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none !important;
}

.asa-btn--primary {
  color: #0a0a0a;
  background: linear-gradient(
    135deg,
    var(--color-sport-lime) 0%,
    #bef264 40%,
    #86efac 100%
  );
  box-shadow: 0 12px 28px -10px rgba(22, 101, 52, 0.45),
    0 0 0 1px rgba(255, 255, 255, 0.35) inset;
}

.asa-btn--primary:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 18px 36px -12px rgba(22, 101, 52, 0.5),
    0 0 0 1px rgba(255, 255, 255, 0.45) inset;
}

.asa-btn--ghost {
  color: rgba(220, 248, 198, 0.95);
  background: rgba(22, 101, 52, 0.35);
  border: 1.5px solid rgba(193, 242, 77, 0.45);
  box-shadow: 0 8px 22px -10px rgba(0, 0, 0, 0.45),
    inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.asa-btn--ghost:hover {
  background: rgba(34, 120, 70, 0.45);
  border-color: rgba(193, 242, 77, 0.65);
  transform: translateY(-1px);
}

.asa-btn--block {
  width: 100%;
}

.asa-btn--arrow .asa-btn-arrow {
  display: inline-flex;
  transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1);
}

.asa-btn--arrow:hover:not(:disabled) .asa-btn-arrow {
  transform: translateX(4px);
}

/* —— 结果卡 —— */
.asa-result-stack {
  display: flex;
  flex-direction: column;
  gap: clamp(16px, 2.4vw, 22px);
}

.asa-result-card {
  position: relative;
  overflow: hidden;
  border-radius: 26px;
  padding: clamp(22px, 3vw, 34px) clamp(18px, 2.6vw, 28px);
  text-align: center;
  background: rgba(255, 255, 255, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 28px 64px -28px rgba(0, 0, 0, 0.6),
    0 0 0 1px rgba(20, 20, 20, 0.05);
}

.asa-result-ribbon {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 5px;
  background: linear-gradient(
    90deg,
    var(--color-sport-teal, #0f7669),
    var(--color-sport-lime),
    var(--color-sport-teal, #0f7669)
  );
}

.asa-result-kicker {
  position: relative;
  margin: 8px 0 12px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.22em;
  color: rgba(22, 101, 52, 0.5);
}

.asa-result-title {
  position: relative;
  margin: 0 0 18px;
  font-family: var(--font-cn-display);
  font-size: clamp(20px, 2.4vw, 24px);
  font-weight: 900;
  color: #166534;
  letter-spacing: -0.02em;
}

.asa-result-stage {
  position: relative;
  margin-bottom: 18px;
}

.asa-result-stage :deep(.stage-tag) {
  font-size: 17px;
  padding: 8px 22px;
  height: auto;
}

.asa-result-desc {
  position: relative;
  margin: 0;
  text-align: left;
  font-family: var(--font-cn-display);
  font-size: 15px;
  line-height: 1.7;
  font-weight: 500;
  color: rgba(21, 64, 42, 0.82);
}

.asa-risk-slot {
  position: relative;
  text-align: left;
}

.mt-lg {
  margin-top: var(--spacing-24, 24px);
}

@media (max-width: 768px) {
  .asa-shell {
    padding-left: clamp(12px, 4vw, 16px);
    padding-right: clamp(12px, 4vw, 16px);
  }

  .asa-hero {
    border-radius: 22px;
    padding: clamp(18px, 4vw, 24px) clamp(14px, 3.5vw, 18px);
  }

  .asa-hero-inner {
    flex-direction: column;
    align-items: stretch;
  }

  .asa-hero-side {
    justify-content: flex-start;
  }

  .asa-flow-card,
  .asa-form-card,
  .asa-result-card {
    border-radius: 22px;
  }

  .asa-flow-current {
    align-items: flex-start;
    text-align: left;
    width: 100%;
  }

  .asa-flow-current-name {
    width: 100%;
    justify-content: center;
    text-align: center;
  }

  .asa-flow-nodes::before {
    display: none;
  }

  .asa-flow-node-ring {
    width: 34px;
    height: 34px;
  }
}

@media (max-width: 520px) {
  .asa-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .asa-actions-primary {
    margin-left: 0 !important;
    order: -1;
    width: 100%;
  }

  .asa-btn--ghost {
    width: 100%;
    order: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .asa-flow-bar-fill,
  .asa-btn,
  .asa-btn-arrow,
  .asa-flow-node-ring {
    transition: none !important;
  }

  .asa-btn--primary:hover:not(:disabled),
  .asa-btn--ghost:hover {
    transform: none;
  }
}
</style>
