<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import StageTag from '@/components/common/StageTag.vue'
import { ChevronLeft, Target, Activity, AlertTriangle, ArrowRight } from 'lucide-vue-next'

const router = useRouter()
const authStore = useAuthStore()

type Stage = 'protect' | 'recover' | 'strengthen' | 'return'

const currentStage = computed<Stage>(() => (authStore.user?.currentStage || 'recover') as Stage)

interface StageGuidance {
  goals: string[]
  trainings: string[]
  cautions: string[]
  nextStageCriteria: string[]
}

const guidanceMap: Record<Stage, StageGuidance> = {
  protect: {
    goals: [
      '减轻肿胀和疼痛',
      '保护受伤组织，避免二次伤害',
      '维持周边肌肉的基础活动'
    ],
    trainings: [
      '冰敷：每次 15-20 分钟，每天 3-4 次',
      '抬高患肢：休息时高于心脏位置',
      '脚趾活动：每组 10 次，每天 3 组',
      '上肢和健侧下肢的轻度活动'
    ],
    cautions: [
      '禁止患侧负重行走',
      '避免长时间下垂患肢',
      '疼痛评分 ≥ 7 分时立即休息并就医'
    ],
    nextStageCriteria: [
      '肿胀基本消退',
      '静息时疼痛评分 ≤ 3 分',
      '可以无痛进行轻度关节活动'
    ]
  },
  recover: {
    goals: [
      '逐步恢复关节活动度',
      '重建基础力量',
      '恢复日常行走能力'
    ],
    trainings: [
      '单脚站立：每组 30 秒，每天 3 组',
      '提踵练习：每组 15 次，每天 3 组',
      '踝关节活动度训练：上下、左右各 10 次',
      '平衡垫站立：每次 30 秒，循序渐进'
    ],
    cautions: [
      '训练时疼痛 > 5 分立即停止',
      '避免跳跃、急停、变向动作',
      '训练后如出现肿胀加重，需减少训练量'
    ],
    nextStageCriteria: [
      '能无痛单脚站立 30 秒',
      '能完成单脚提踵 15 次以上',
      '日常行走无明显不适'
    ]
  },
  strengthen: {
    goals: [
      '提升本体感觉',
      '增强爆发力和稳定性',
      '为重返运动做准备'
    ],
    trainings: [
      '原地小跳：每组 20 次，每天 3 组',
      '侧向移动训练：左右各 10 次',
      '敏捷梯训练：循序渐进',
      '专项动作模拟（轻强度）'
    ],
    cautions: [
      '训练前充分热身',
      '运动中如有不稳感请暂停',
      '建议穿戴护踝'
    ],
    nextStageCriteria: [
      '能无痛完成连续单脚跳跃',
      '侧向移动无不稳感',
      '专项动作可正常完成'
    ]
  },
  return: {
    goals: [
      '逐步恢复完整训练强度',
      '完成专项技术动作',
      '安全重返赛场'
    ],
    trainings: [
      '专项技术训练（中强度起步）',
      '对抗性练习（循序渐进）',
      '全场比赛模拟（限时）',
      '维持力量和平衡训练'
    ],
    cautions: [
      '比赛或对抗前充分热身',
      '注意训练后恢复，避免过度疲劳',
      '出现疼痛或不稳感请回归上一阶段'
    ],
    nextStageCriteria: [
      '已可完成完整训练任务',
      '近 4 周无疼痛复发',
      '通过教练的最终评估'
    ]
  }
}

const guidance = computed<StageGuidance>(() => guidanceMap[currentStage.value])

const stageDescription: Record<Stage, string> = {
  protect: '当前以休息和消肿为主，避免负重活动。',
  recover: '当前逐步恢复关节活动度和基础力量。',
  strengthen: '当前提升本体感觉和运动能力。',
  return: '当前进行专项训练，准备重返运动。'
}

function goBack() {
  router.push('/profile')
}
</script>

<template>
  <div class="tgv-page">
    <div class="tgv-shell">
      <button type="button" class="tgv-back" @click="goBack">
        <ChevronLeft :size="18" stroke-width="2.2" aria-hidden="true" />
        返回我的
      </button>

      <header class="tgv-hero" aria-labelledby="tgv-hero-title">
        <div class="tgv-hero-bg" aria-hidden="true" />
        <div class="tgv-hero-spot" aria-hidden="true" />
        <div class="tgv-hero-inner">
          <span class="tgv-hero-en">TRAINING GUIDE · 阶段安排</span>
          <h1 id="tgv-hero-title" class="tgv-hero-title">训练指导</h1>
          <p class="tgv-hero-sub">
            查看当前阶段的训练安排和注意事项
          </p>
        </div>
      </header>

      <section class="tgv-stage-card" aria-labelledby="tgv-stage-label">
        <div class="tgv-stage-head">
          <span id="tgv-stage-label" class="tgv-stage-label">当前阶段</span>
          <StageTag :stage="currentStage" />
        </div>
        <p class="tgv-stage-desc">{{ stageDescription[currentStage] }}</p>
      </section>

      <section class="tgv-panel" aria-labelledby="tgv-goals-title">
        <div class="tgv-panel-head">
          <span class="tgv-icon-wrap" aria-hidden="true">
            <Target :size="18" stroke-width="2.2" />
          </span>
          <h2 id="tgv-goals-title" class="tgv-panel-title">本阶段目标</h2>
        </div>
        <ul class="tgv-list">
          <li v-for="(g, idx) in guidance.goals" :key="idx">{{ g }}</li>
        </ul>
      </section>

      <section class="tgv-panel" aria-labelledby="tgv-train-title">
        <div class="tgv-panel-head">
          <span class="tgv-icon-wrap" aria-hidden="true">
            <Activity :size="18" stroke-width="2.2" />
          </span>
          <h2 id="tgv-train-title" class="tgv-panel-title">建议训练</h2>
        </div>
        <ul class="tgv-list">
          <li v-for="(t, idx) in guidance.trainings" :key="idx">{{ t }}</li>
        </ul>
      </section>

      <section class="tgv-panel tgv-panel--alert" aria-labelledby="tgv-caution-title">
        <div class="tgv-panel-head">
          <span class="tgv-icon-wrap tgv-icon-wrap--alert" aria-hidden="true">
            <AlertTriangle :size="18" stroke-width="2.2" />
          </span>
          <h2 id="tgv-caution-title" class="tgv-panel-title">注意事项</h2>
          <span class="tgv-pill" aria-hidden="true">风险提醒</span>
        </div>
        <ul class="tgv-list tgv-list--alert">
          <li v-for="(c, idx) in guidance.cautions" :key="idx">{{ c }}</li>
        </ul>
      </section>

      <section class="tgv-panel" aria-labelledby="tgv-next-title">
        <div class="tgv-panel-head">
          <span class="tgv-icon-wrap" aria-hidden="true">
            <ArrowRight :size="18" stroke-width="2.2" />
          </span>
          <h2 id="tgv-next-title" class="tgv-panel-title">进入下一阶段标准</h2>
        </div>
        <ul class="tgv-list">
          <li v-for="(n, idx) in guidance.nextStageCriteria" :key="idx">{{ n }}</li>
        </ul>
      </section>

      <p class="tgv-footnote">
        以上内容为训练营建议，不构成医学诊断。如有疼痛加重或其他异常，请及时就医。
      </p>
    </div>
  </div>
</template>

<style scoped>
.tgv-page {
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

.tgv-shell {
  width: 100%;
  max-width: min(920px, 100%);
  margin: 0 auto;
  padding: clamp(14px, 2.4vw, 24px) clamp(12px, 2.6vw, 24px)
    clamp(100px, 16vh, 128px);
  box-sizing: border-box;
}

.tgv-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-bottom: clamp(12px, 2vw, 16px);
  padding: 8px 12px 8px 4px;
  border: none;
  border-radius: 999px;
  background: rgba(8, 12, 9, 0.45);
  color: rgba(220, 231, 210, 0.88);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: color 0.2s ease, background 0.2s ease;
}

.tgv-back:hover {
  color: #ecfccb;
  background: rgba(15, 24, 18, 0.65);
}

.tgv-hero {
  position: relative;
  overflow: hidden;
  border-radius: 22px;
  margin-bottom: clamp(12px, 2vw, 16px);
  padding: clamp(18px, 2.8vw, 26px) clamp(16px, 2.6vw, 24px);
  color: #f4f4f0;
  box-shadow: 0 22px 52px -22px rgba(0, 0, 0, 0.72),
    0 0 0 1px rgba(193, 242, 77, 0.16),
    0 0 40px -18px rgba(193, 242, 77, 0.1);
}

.tgv-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(145deg, #0a120c 0%, #0d1812 44%, #050805 100%);
}

.tgv-hero-spot {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(
      65% 50% at 92% 0%,
      rgba(193, 242, 77, 0.16),
      transparent 52%
    ),
    radial-gradient(55% 42% at 0% 100%, rgba(15, 118, 110, 0.18), transparent 52%);
  pointer-events: none;
}

.tgv-hero-inner {
  position: relative;
  z-index: 1;
}

.tgv-hero-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(167, 211, 167, 0.55);
  margin-bottom: 8px;
}

.tgv-hero-title {
  margin: 0 0 8px;
  font-family: var(--font-cn-display);
  font-size: clamp(26px, 5vw, 36px);
  font-weight: 900;
  letter-spacing: -0.03em;
  line-height: 1.08;
  color: var(--color-sport-lime, #c1f24d);
  text-shadow: 0 0 32px rgba(193, 242, 77, 0.28),
    0 2px 0 rgba(0, 0, 0, 0.32);
}

.tgv-hero-sub {
  margin: 0;
  max-width: 32em;
  font-family: var(--font-cn-display);
  font-size: clamp(13px, 1.35vw, 15px);
  font-weight: 500;
  line-height: 1.55;
  color: rgba(220, 231, 210, 0.86);
}

.tgv-stage-card {
  border-radius: 22px;
  margin-bottom: clamp(12px, 2vw, 16px);
  padding: clamp(16px, 2.2vw, 22px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.52),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  position: relative;
  overflow: hidden;
}

.tgv-stage-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
  border-radius: 3px 0 0 3px;
  background: linear-gradient(180deg, #c1f24d 0%, #166534 100%);
}

.tgv-stage-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.tgv-stage-label {
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.45);
}

.tgv-stage-card :deep(.stage-tag) {
  height: auto;
  min-height: 28px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 800;
}

.tgv-stage-desc {
  margin: 0;
  font-size: 14px;
  line-height: 1.65;
  font-weight: 500;
  color: rgba(51, 65, 85, 0.82);
}

.tgv-panel {
  border-radius: 22px;
  margin-bottom: clamp(12px, 2vw, 16px);
  padding: clamp(14px, 2.2vw, 20px);
  background: rgba(255, 255, 255, 0.97);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 20px 48px -24px rgba(0, 0, 0, 0.48),
    0 0 0 1px rgba(20, 20, 20, 0.04);
  box-sizing: border-box;
}

.tgv-panel--alert {
  border-color: rgba(193, 242, 77, 0.22);
  box-shadow: 0 22px 52px -24px rgba(0, 0, 0, 0.52),
    0 0 0 1px rgba(193, 242, 77, 0.12);
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.98) 0%,
    rgba(236, 252, 203, 0.35) 100%
  );
}

.tgv-panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.tgv-icon-wrap {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(220, 252, 231, 0.95);
  color: #166534;
  box-shadow: inset 0 0 0 1px rgba(34, 197, 94, 0.18);
}

.tgv-icon-wrap--alert {
  background: rgba(254, 249, 195, 0.95);
  color: #a16207;
  box-shadow: inset 0 0 0 1px rgba(234, 179, 8, 0.25);
}

.tgv-panel-title {
  margin: 0;
  flex: 1;
  min-width: 0;
  font-family: var(--font-cn-display);
  font-size: 16px;
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #14532d;
}

.tgv-pill {
  margin-left: auto;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #166534;
  background: rgba(220, 252, 231, 0.95);
  border: 1px solid rgba(34, 197, 94, 0.25);
}

.tgv-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tgv-list li {
  position: relative;
  padding: 12px 12px 12px 16px;
  border-radius: 14px;
  font-size: 14px;
  line-height: 1.55;
  font-weight: 500;
  color: rgba(15, 23, 42, 0.88);
  background: rgba(248, 250, 252, 0.9);
  border: 1px solid rgba(22, 101, 52, 0.08);
}

.tgv-list li::before {
  content: '';
  position: absolute;
  left: 8px;
  top: 50%;
  transform: translateY(-50%);
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.15);
}

.tgv-list--alert li {
  background: rgba(255, 251, 235, 0.95);
  border-color: rgba(234, 179, 8, 0.2);
  color: rgba(69, 47, 12, 0.9);
}

.tgv-list--alert li::before {
  background: #ca8a04;
  box-shadow: 0 0 0 3px rgba(234, 179, 8, 0.2);
}

.tgv-footnote {
  margin: 0;
  padding: 8px 4px 0;
  font-size: 12px;
  line-height: 1.65;
  text-align: center;
  color: rgba(167, 189, 167, 0.55);
}
</style>
