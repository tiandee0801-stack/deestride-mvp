<script setup lang="ts">
import { ref, computed, onMounted, onActivated } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getUserStatus } from '@/api/users'
import { getCoachReplies } from '@/api/coachReplies'
import { getOptionalUserId } from '@/utils/authUser'
import {
  countUnreadCoachFeedback,
  formatCoachFeedbackUnreadBadge
} from '@/utils/coachFeedbackUnread'
import { formatDisplayStage, mapBackendStageToKey } from '@/utils/userStatus'
import {
  CheckCircle,
  ArrowRight,
  ArrowUpRight,
  Activity,
  Sparkles,
  Target
} from 'lucide-vue-next'

import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import StageTimeline from '@/components/common/StageTimeline.vue'
import AnimatedNumber from '@/components/common/AnimatedNumber.vue'

import type { UserStatus } from '@/api/types'

import { getStageGuidance, type Stage } from '@/utils/stageGuidance'

const router = useRouter()
const authStore = useAuthStore()

const loading = ref(true)
const userStatus = ref<UserStatus | null>(null)
const stats = ref({
  totalCheckins: 0,
  consecutiveCheckins: 0,
  totalLogs: 0,
  stageDays: 0
})
const hasAssessment = ref(false)
const displayStageLabel = ref('待评估')
const coachFeedbackUnread = ref(0)
const coachFeedbackUnreadLabel = computed(() =>
  formatCoachFeedbackUnreadBadge(coachFeedbackUnread.value)
)

const currentStage = computed<Stage | null>(() => {
  if (!userStatus.value?.has_assessment) return null
  return mapBackendStageToKey(userStatus.value.current_stage)
})
const stageInfo = computed(() =>
  currentStage.value ? getStageGuidance(currentStage.value) : {
    label: '待评估',
    labelEn: 'PENDING',
    description: '完成自测建档后，将为你匹配当前康复阶段与训练建议。',
    goals: [],
    trainings: [],
    cautions: [],
    nextStageCriteria: ['完成首次自测建档', '了解当前脚踝恢复阶段']
  }
)
const todayTasks = computed(() => stageInfo.value.trainings.slice(0, 2))

const username = computed(() => authStore.user?.username || '同学')

// stage 对应的中文 stage 描述短语，给 hero sub-line
const stagePhrase = computed(() => {
  if (!currentStage.value) return '待评估 · 完成建档后开启阶段训练'
  switch (currentStage.value) {
    case 'protect':    return '修复期 · 让脚踝先安静下来'
    case 'recover':    return '恢复期 · 让脚踝重新走稳'
    case 'strengthen': return '强化期 · 让脚踝有力量'
    case 'return':     return '重返期 · 让脚踝回到球场'
    default:           return ''
  }
})

const todayCheckin = computed(() => {
  if (!userStatus.value?.today_checked_in) return null
  if (userStatus.value.latest_pain_score == null) return { painScore: 0 }
  return { painScore: userStatus.value.latest_pain_score }
})

onMounted(() => {
  void loadDashboardData()
})

onActivated(() => {
  void loadDashboardData()
})

async function loadDashboardData() {
  const userId = getOptionalUserId(authStore.user)
  if (!userId) {
    router.push('/login')
    return
  }
  try {
    const status = await getUserStatus()
    userStatus.value = status
    displayStageLabel.value = formatDisplayStage(status.current_stage)
    stats.value = {
      totalCheckins: status.total_checkins ?? 0,
      consecutiveCheckins: status.consecutive_days ?? 0,
      totalLogs: status.total_training_logs ?? 0,
      stageDays: status.consecutive_days ?? 0
    }
    hasAssessment.value = !!status.has_assessment
  } catch (e) {
    console.error('[DashboardView] getUserStatus failed', e)
    userStatus.value = null
    stats.value = {
      totalCheckins: 0,
      consecutiveCheckins: 0,
      totalLogs: 0,
      stageDays: 0
    }
    hasAssessment.value = false
    displayStageLabel.value = '待评估'
  } finally {
    loading.value = false
  }
  void loadCoachFeedbackUnread()
}

async function loadCoachFeedbackUnread() {
  const userId = getOptionalUserId(authStore.user)
  if (!userId) {
    coachFeedbackUnread.value = 0
    return
  }
  try {
    const raw = await getCoachReplies({ user_id: userId })
    const list = Array.isArray(raw) ? raw : []
    coachFeedbackUnread.value = countUnreadCoachFeedback(list, userId)
  } catch (e) {
    console.warn('[DashboardView] coach feedback unread check failed', e)
    coachFeedbackUnread.value = 0
  }
}

function goToCheckin()    { router.push('/checkin') }
function goToAssessment() { router.push('/assessment') }
function goToGuidance()   { router.push('/training-guidance') }
function goToFeedback()   { router.push('/coach-feedback') }
function goToMyAssessments() { router.push('/my-assessments') }
function goToTickets()    { router.push('/tickets') }
</script>

<template>
  <div class="dash">
    <LoadingSkeleton v-if="loading" type="card" />

    <template v-else>
      <!-- =================================================== -->
      <!-- ===================== HERO ======================== -->
      <!-- =================================================== -->
      <section class="hero" aria-labelledby="hero-title">
        <!-- 深 slate 底 + 极轻 spotlight -->
        <div class="hero-bg" aria-hidden="true" />
        <div class="hero-spot" aria-hidden="true" />

        <!-- 极大 ghost wordmark（stage EN）背景 -->
        <span class="hero-mega camp-mega-en" aria-hidden="true">
          {{ stageInfo.labelEn }}
        </span>

        <!-- micro top bar -->
        <div class="hero-top camp-rise camp-rise-d1">
          <span class="hero-live" aria-hidden="true">
            <span class="hero-live-dot" />
            <span class="hero-live-text">LIVE · 训练中</span>
          </span>
          <span class="hero-top-sep">/</span>
          <span class="hero-top-meta">
            TRAINING&nbsp;CAMP · 训练第
            <strong>{{ stats.stageDays }}</strong>
            天
          </span>
          <span class="hero-top-sep">/</span>
          <span class="hero-top-meta hero-top-stage">
            {{ stageInfo.labelEn }} PHASE
          </span>
        </div>

        <!-- HERO MAIN ROW -->
        <div class="hero-row">
          <!-- 左：巨字标题 + 副标 + CTA -->
          <div class="hero-left">
            <div class="hero-eyebrow camp-rise camp-rise-d2">
              <span class="hero-eyebrow-bar" aria-hidden="true" />
              <span class="hero-eyebrow-text">
                {{ username }} 的今日训练计划
              </span>
            </div>

            <h1 id="hero-title" class="hero-title camp-mega-cn camp-rise camp-rise-d2">
              重返球场
              <br />
              <span class="hero-title-line2">
                从今天的<span class="hero-title-accent">一步</span>开始
              </span>
            </h1>

            <p class="hero-sub camp-rise camp-rise-d3">
              {{ stageInfo.description }}
            </p>

            <div class="hero-ctas camp-rise camp-rise-d4">
              <button
                type="button"
                class="camp-cta-strong camp-cta-strong-light camp-arrow-host"
                @click="goToCheckin"
              >
                <span>{{ todayCheckin ? '查看今日打卡' : '开始今日打卡' }}</span>
                <span class="cta-arrow camp-arrow">
                  <ArrowRight :size="20" />
                </span>
              </button>
              <button
                type="button"
                class="camp-cta-ghost camp-cta-ghost-light camp-arrow-host"
                @click="goToGuidance"
              >
                <Activity :size="16" />
                <span>查看本阶段训练</span>
                <span class="camp-arrow"><ArrowRight :size="16" /></span>
              </button>
              <router-link :to="{ name: 'chat' }" class="hero-ask">问 AI</router-link>
            </div>
          </div>

          <!-- 中间：lime accent 竖条 -->
          <div class="hero-divider camp-rise camp-rise-d3" aria-hidden="true">
            <div class="hero-divider-line camp-lime-bar" />
            <div class="hero-divider-tag">
              <span class="hero-divider-tag-en">STAGE</span>
              <span class="hero-divider-tag-num">0{{
                currentStage
                  ? ({ protect: 1, recover: 2, strengthen: 3, return: 4 } as const)[currentStage]
                  : 0
              }}</span>
              <span class="hero-divider-tag-of">/ 04</span>
            </div>
          </div>

          <!-- 右：玻璃浮卡（阶段卡 / 今日任务卡） -->
          <div class="hero-right camp-rise camp-rise-d4">
            <!-- Stage badge card -->
            <article class="stage-card">
              <div class="stage-card-row">
                <span class="stage-card-eyebrow">PHASE</span>
                <span class="stage-card-pulse" aria-hidden="true" />
              </div>
              <div class="stage-card-name">
                <span class="stage-card-en">{{ stageInfo.labelEn }}</span>
                <span class="stage-card-cn">{{ stageInfo.label }}</span>
              </div>
              <p class="stage-card-phrase">{{ stagePhrase }}</p>
              <div class="stage-card-foot">
                <span class="stage-card-foot-key">下一阶段标准</span>
                <span class="stage-card-foot-val">
                  {{ stageInfo.nextStageCriteria[0] }}
                </span>
              </div>
            </article>

            <!-- 今日任务三层叠卡 -->
            <div
              class="today-wrap camp-arrow-host"
              role="button"
              tabindex="0"
              :aria-label="`今日建议练习，共 ${stageInfo.trainings.length} 项`"
              @click="goToGuidance"
              @keydown.enter="goToGuidance"
              @keydown.space.prevent="goToGuidance"
            >
              <div class="today-back today-back-3" aria-hidden="true" />
              <div class="today-back today-back-2" aria-hidden="true" />
              <div class="today-back today-back-1" aria-hidden="true" />

              <article class="today-front">
                <header class="today-head">
                  <span class="today-eyebrow">
                    <Sparkles :size="11" />
                    TODAY
                  </span>
                  <span class="today-go camp-arrow" aria-hidden="true">
                    <ArrowUpRight :size="16" />
                  </span>
                </header>

                <ol class="today-list">
                  <li v-for="(t, idx) in todayTasks" :key="idx" class="today-item">
                    <span class="today-idx">{{ String(idx + 1).padStart(2, '0') }}</span>
                    <span class="today-text">{{ t }}</span>
                  </li>
                </ol>

                <footer class="today-foot">
                  <span>共 {{ stageInfo.trainings.length }} 项</span>
                  <span class="today-foot-go">
                    查看完整训练 <span class="camp-arrow"><ArrowRight :size="12" /></span>
                  </span>
                </footer>
              </article>
            </div>
          </div>
        </div>

        <!-- HERO 底部 HUD 数据条（深 slate 内 highlight 行） -->
        <div class="hud camp-rise camp-rise-d5" role="group" aria-label="今日训练状态">
          <div class="hud-col">
            <span class="hud-label">CHECK-IN · 打卡</span>
            <span class="hud-value">
              <template v-if="todayCheckin">
                <CheckCircle :size="18" class="hud-ok" />
                <span class="hud-text-lg">已完成</span>
              </template>
              <template v-else>
                <span class="hud-warn-dot" aria-hidden="true" />
                <span class="hud-text-lg hud-text-warn">未打卡</span>
              </template>
            </span>
          </div>
          <div class="hud-col hud-col-divider">
            <span class="hud-label">PAIN · 疼痛</span>
            <span class="hud-value hud-baseline">
              <template v-if="todayCheckin">
                <span class="hud-num">{{ todayCheckin.painScore }}</span>
                <span class="hud-num-unit">/ 10</span>
              </template>
              <template v-else>
                <span class="hud-text-muted">—</span>
              </template>
            </span>
          </div>
          <div class="hud-col hud-col-divider hud-col-streak">
            <span class="hud-label hud-label-accent">STREAK · 连续</span>
            <span class="hud-value hud-baseline">
              <span class="hud-num hud-num-xl">
                <AnimatedNumber :value="stats.consecutiveCheckins" :delay="200" />
              </span>
              <span class="hud-num-unit hud-num-unit-accent">天</span>
            </span>
          </div>
          <div class="hud-col hud-col-divider hud-col-total">
            <span class="hud-label">TOTAL · 累计训练</span>
            <span class="hud-value hud-baseline">
              <span class="hud-num">
                <AnimatedNumber :value="stats.totalLogs" :delay="280" />
              </span>
              <span class="hud-num-unit">次</span>
            </span>
          </div>
        </div>
      </section>

      <!-- =================================================== -->
      <!-- ================ MARQUEE STRIP ==================== -->
      <!-- =================================================== -->
      <div class="marquee-strip camp-marquee" aria-hidden="true">
        <div class="camp-marquee-track">
          <span class="camp-marquee-item" v-for="g in 2" :key="g">
            <span>RETURN&nbsp;TO&nbsp;COURT</span>
            <span class="camp-marquee-dot" />
            <span class="camp-marquee-item-ghost">脚踝训练营</span>
            <span class="camp-marquee-dot" />
            <span>{{ stageInfo.labelEn }}&nbsp;PHASE</span>
            <span class="camp-marquee-dot" />
            <span class="camp-marquee-item-ghost">DAY&nbsp;{{ stats.stageDays }}</span>
            <span class="camp-marquee-dot" />
            <span>RECOVER&nbsp;·&nbsp;STRENGTHEN</span>
            <span class="camp-marquee-dot" />
            <span class="camp-marquee-item-ghost">ANKLE&nbsp;·&nbsp;CAMP</span>
          </span>
        </div>
      </div>

      <!-- =================================================== -->
      <!-- ================ STAGE TIMELINE =================== -->
      <!-- =================================================== -->
      <section class="stage-section camp-rise camp-rise-d2">
        <header class="section-head">
          <div class="section-head-text">
            <span class="section-eyebrow camp-eyebrow-sport">
              <Target :size="12" /> Progress · 康复进度
            </span>
            <h2 class="section-title camp-mega-cn">
              你正在
              <span class="stage-pill" :class="currentStage ? `stage-pill-${currentStage}` : 'stage-pill-pending'">
                {{ stageInfo.labelEn }}
                <span class="stage-pill-cn">{{ stageInfo.label }}</span>
              </span>
            </h2>
          </div>
          <div class="next-criteria">
            <span class="next-criteria-label">下一阶段要达到</span>
            <ul class="next-criteria-list">
              <li
                v-for="(c, i) in stageInfo.nextStageCriteria.slice(0, 2)"
                :key="i"
              >
                <span class="check" aria-hidden="true">✓</span>
                {{ c }}
              </li>
            </ul>
          </div>
        </header>

        <div v-if="currentStage" class="stage-timeline-wrap">
          <StageTimeline :current="currentStage" />
        </div>
        <p v-else class="stage-pending-tip">完成自测建档后，将在这里展示你的康复阶段进度。</p>
      </section>

      <!-- =================================================== -->
      <!-- ============ ASSESSMENT BANNER (cond) ============= -->
      <!-- =================================================== -->
      <div
        v-if="!hasAssessment"
        class="assess-banner camp-rise camp-rise-d3 camp-arrow-host"
        role="button"
        tabindex="0"
        @click="goToAssessment"
        @keydown.enter="goToAssessment"
        @keydown.space.prevent="goToAssessment"
      >
        <span class="assess-banner-mark">
          <span class="assess-banner-mark-en">START</span>
          <span class="assess-banner-mark-num">01</span>
        </span>
        <div class="assess-banner-text">
          <span class="assess-banner-title">先完成自测，定位你的阶段</span>
          <span class="assess-banner-desc">
            约 3 分钟，根据你的回答返回本阶段训练建议
          </span>
        </div>
        <span class="assess-banner-cta">
          去自测
          <span class="camp-arrow"><ArrowRight :size="16" /></span>
        </span>
      </div>

      <!-- =================================================== -->
      <!-- ============= EDITORIAL MIXED GRID ================ -->
      <!-- =================================================== -->
      <section class="grid-section camp-rise camp-rise-d3">
        <header class="section-head section-head-row">
          <div class="section-head-text">
            <span class="section-eyebrow camp-eyebrow-sport">
              <Activity :size="12" /> Stats · 训练数据
            </span>
            <h2 class="section-title camp-mega-cn">本周训练面板</h2>
          </div>
        </header>

        <div class="editorial-grid">
          <!-- BIG dark tile: 连续打卡 (Nike data wall feel) -->
          <article class="tile tile-big-dark">
            <header class="tile-head">
              <span class="tile-eyebrow tile-eyebrow-light">STREAK · 连续打卡</span>
              <span class="tile-live">
                <span class="tile-live-dot" />
                LIVE
              </span>
            </header>

            <!-- 巨大数字 -->
            <div class="tile-big-numwrap">
              <span class="tile-big-num camp-mega-num">
                <AnimatedNumber :value="stats.consecutiveCheckins" :delay="260" />
              </span>
              <span class="tile-big-unit">天</span>
            </div>

            <!-- 装饰巨字 -->
            <span class="tile-big-ghost camp-mega-en" aria-hidden="true">
              KEEP&nbsp;UP
            </span>

            <footer class="tile-big-foot">
              <div class="tile-big-meta">
                <span class="tile-big-meta-k">累计打卡</span>
                <span class="tile-big-meta-v">
                  <AnimatedNumber :value="stats.totalCheckins" :delay="320" />
                </span>
              </div>
              <div class="tile-big-divider" aria-hidden="true" />
              <div class="tile-big-meta">
                <span class="tile-big-meta-k">本阶段天数</span>
                <span class="tile-big-meta-v">
                  <AnimatedNumber :value="stats.stageDays" :delay="360" />
                </span>
              </div>
            </footer>
          </article>

          <!-- DARK CTA tile: 去打卡 -->
          <article
            class="tile tile-checkin camp-arrow-host"
            role="button"
            tabindex="0"
            @click="goToCheckin"
            @keydown.enter="goToCheckin"
          >
            <header class="tile-head">
              <span class="tile-eyebrow">CHECK-IN · 今日打卡</span>
              <span class="tile-corner-num">02</span>
            </header>
            <h3 class="tile-checkin-title">
              {{ todayCheckin ? '今日已打卡' : '现在去打卡' }}
            </h3>
            <p class="tile-checkin-desc">
              {{ todayCheckin
                ? '可以补充训练后的疼痛和肿胀'
                : '一分钟更新今天的状态' }}
            </p>
            <footer class="tile-checkin-cta">
              <span>{{ todayCheckin ? '更新备注' : '打卡' }}</span>
              <span class="camp-arrow"><ArrowRight :size="18" /></span>
            </footer>
          </article>

          <!-- GLASS tile: 教练反馈 -->
          <article
            class="tile tile-feedback camp-arrow-host"
            role="button"
            tabindex="0"
            @click="goToFeedback"
            @keydown.enter="goToFeedback"
          >
            <header class="tile-head">
              <span class="tile-eyebrow">FEEDBACK · 教练反馈</span>
              <span class="tile-corner-num">03</span>
            </header>
            <h3 class="tile-feedback-title">
              <span class="service-title-with-badge">
                教练反馈
                <span
                  v-if="coachFeedbackUnread > 0"
                  class="coach-feedback-unread-badge coach-feedback-unread-badge--title"
                  :aria-label="`未读教练反馈 ${coachFeedbackUnreadLabel}`"
                >{{ coachFeedbackUnreadLabel }}</span>
              </span>
            </h3>
            <p class="tile-feedback-desc">查看最近的训练建议和指引</p>
            <footer class="tile-feedback-cta">
              <span>进入反馈</span>
              <span class="camp-arrow"><ArrowRight :size="16" /></span>
            </footer>
          </article>

          <!-- WIDE light tile: 累计训练 -->
          <article class="tile tile-wide">
            <div class="tile-wide-col">
              <span class="tile-eyebrow">TOTAL · 累计训练</span>
              <div class="tile-wide-numwrap">
                <span class="tile-wide-num camp-mega-num">
                  <AnimatedNumber :value="stats.totalLogs" :delay="320" />
                </span>
                <span class="tile-wide-unit">次</span>
              </div>
              <span class="tile-wide-meta">
                打卡 <strong>{{ stats.totalCheckins }}</strong> 次 ·
                本阶段 <strong>{{ stats.stageDays }}</strong> 天
              </span>
            </div>
          </article>
        </div>
      </section>

      <!-- =================================================== -->
      <!-- =================== MORE GRID ===================== -->
      <!-- =================================================== -->
      <section class="more-section camp-rise camp-rise-d4">
        <header class="section-head">
          <div class="section-head-text">
            <span class="section-eyebrow camp-eyebrow-sport">
              MORE · 训练营其他入口
            </span>
            <h2 class="section-title-sm camp-mega-cn">还可以做这些</h2>
          </div>
        </header>
        <div class="more-grid">
          <button class="more-card camp-arrow-host" @click="goToGuidance">
            <span class="more-card-num">A</span>
            <span class="more-card-text">
              <span class="more-card-title">训练指导</span>
              <span class="more-card-desc">本阶段完整动作 / 注意事项</span>
            </span>
            <span class="camp-arrow more-card-arrow">
              <ArrowRight :size="15" />
            </span>
          </button>
          <button class="more-card camp-arrow-host" @click="goToMyAssessments">
            <span class="more-card-num">B</span>
            <span class="more-card-text">
              <span class="more-card-title">我的自测</span>
              <span class="more-card-desc">回看历次自测和阶段建议</span>
            </span>
            <span class="camp-arrow more-card-arrow">
              <ArrowRight :size="15" />
            </span>
          </button>
          <button class="more-card camp-arrow-host" @click="goToTickets">
            <span class="more-card-num">C</span>
            <span class="more-card-text">
              <span class="more-card-title">风险提示</span>
              <span class="more-card-desc">由打卡 / 日志触发的训练提醒</span>
            </span>
            <span class="camp-arrow more-card-arrow">
              <ArrowRight :size="15" />
            </span>
          </button>
        </div>
      </section>

      <p class="dash-foot">
        训练营内容为康复训练建议，不构成医学诊断。如有不适请暂停训练并联系教练。
      </p>
    </template>
  </div>
</template>

<style scoped>
/* ============================================================
   GLOBAL: dashboard 把脏黄底干掉，自己绘制冷白色调
   ============================================================ */
.dash {
  /* 首页 hero 全宽铺满，顶部间距由 hero 自身 padding 控制 */
  width: 100%;
}

/* ============================================================
   HERO — 全宽深 slate 巨字 Nike-style
   ============================================================ */
.hero {
  position: relative;
  /* full-bleed：突破 .user-content max-width 1200 + padding */
  width: 100vw;
  margin-left: calc(50% - 50vw);
  margin-top: 0;
  margin-bottom: 0;
  padding: clamp(40px, 6vw, 88px) clamp(20px, calc(50vw - 580px), 60px)
    clamp(0px, 1vw, 8px);
  overflow: hidden;
  color: var(--color-white-cloud);
  isolation: isolate;
}

/* 顶端 18px 极轻渐变：softening nav 玻璃和 hero 之间的接缝
   靠最上方略亮一丝，往下淡出，与 nav 的 backdrop-blur 自然衔接 */
.hero::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 24px;
  background: linear-gradient(
    to bottom,
    rgba(255, 255, 255, 0.07),
    transparent
  );
  z-index: 2;
  pointer-events: none;
}

.hero-bg {
  position: absolute;
  inset: 0;
  background: var(--camp-hero-dark);
  z-index: 0;
}
.hero-spot {
  position: absolute;
  inset: 0;
  background: var(--camp-hero-spot);
  z-index: 0;
  pointer-events: none;
}

/* 巨大 ghost wordmark */
.hero-mega {
  position: absolute;
  left: 50%;
  bottom: 8%;
  transform: translateX(-50%);
  font-size: clamp(160px, 24vw, 380px);
  color: transparent;
  -webkit-text-stroke: 1.5px rgba(255, 255, 255, 0.045);
          text-stroke: 1.5px rgba(255, 255, 255, 0.045);
  pointer-events: none;
  user-select: none;
  z-index: 0;
  white-space: nowrap;
  letter-spacing: -0.06em;
  line-height: 1;
}

/* top micro bar */
.hero-top {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 12px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.55);
  margin-bottom: clamp(28px, 4vw, 56px);
  flex-wrap: wrap;
}
.hero-live {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-sport-lime);
  letter-spacing: 0.2em;
}
.hero-live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: var(--camp-lime-glow);
  animation: camp-glow 2s ease-in-out infinite;
}
.hero-live-text { color: var(--color-sport-lime); font-weight: 700; }
.hero-top-sep { color: rgba(255, 255, 255, 0.18); font-weight: 400; }
.hero-top-meta {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.hero-top-meta strong {
  color: var(--color-white-cloud);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  margin: 0 1px;
}
.hero-top-stage { color: var(--color-white-cloud); }

/* ====== HERO MAIN ROW (60/divider/40 on desktop) ====== */
.hero-row {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) auto minmax(280px, 0.95fr);
  gap: clamp(20px, 3vw, 48px);
  align-items: stretch;
  padding-bottom: clamp(32px, 4.4vw, 56px);
}

/* === LEFT === */
.hero-left {
  display: flex;
  flex-direction: column;
  gap: clamp(14px, 2vw, 22px);
  min-width: 0;
}

.hero-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.6);
}
.hero-eyebrow-bar {
  width: 24px;
  height: 1.5px;
  background: var(--color-sport-lime);
  flex-shrink: 0;
}
.hero-eyebrow-text {
  text-transform: none;
  letter-spacing: 0.05em;
  font-size: 13px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.75);
  font-family: var(--font-cn-display);
}

/* MAIN TITLE — Nike sized */
.hero-title {
  margin: 0;
  font-size: clamp(48px, 9.2vw, 124px);
  color: var(--color-white-cloud);
  font-weight: 800;
  text-wrap: balance;
  line-height: 0.94;
}
.hero-title-line2 {
  display: block;
  font-size: 0.74em;
  color: var(--color-white-cloud);
  letter-spacing: -0.025em;
  margin-top: 0.12em;
}
.hero-title-accent {
  position: relative;
  display: inline-block;
  color: var(--color-ink-pure);
  padding: 0 0.16em;
  margin: 0 0.04em;
  background: var(--color-sport-lime);
  border-radius: 6px;
  transform: skewX(-6deg);
  box-shadow: 0 0 24px rgba(193, 242, 77, 0.4);
}

.hero-sub {
  font-family: var(--font-cn-display);
  font-size: clamp(15px, 1.3vw, 17px);
  color: rgba(255, 255, 255, 0.7);
  line-height: 1.6;
  max-width: 480px;
  margin: 0;
}

/* CTAs */
.hero-ask {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  color: #fff;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.hero-ctas {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: clamp(4px, 1vw, 12px);
}

.camp-cta-ghost-light {
  border-color: rgba(255, 255, 255, 0.32) !important;
  color: var(--color-white-cloud) !important;
}
.camp-cta-ghost-light:hover {
  background: rgba(255, 255, 255, 0.08) !important;
  border-color: rgba(255, 255, 255, 0.6) !important;
}

.cta-arrow {
  background: var(--color-sport-lime);
  color: var(--color-ink-pure);
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

/* === MIDDLE: lime divider === */
.hero-divider {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: stretch;
  width: 84px;
  flex-shrink: 0;
}
.hero-divider-line {
  flex: 1;
  width: 4px;
  min-height: 120px;
}
.hero-divider-tag {
  position: absolute;
  top: clamp(40px, 6vw, 80px);
  left: 50%;
  transform: translateX(-50%) rotate(-90deg);
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.32em;
  text-transform: uppercase;
  color: var(--color-sport-lime);
  white-space: nowrap;
  transform-origin: center;
}
.hero-divider-tag-num {
  color: var(--color-white-cloud);
  font-size: 14px;
  font-weight: 900;
  letter-spacing: -0.02em;
}
.hero-divider-tag-of {
  color: rgba(255, 255, 255, 0.4);
  font-size: 11px;
  font-weight: 600;
}

/* === RIGHT: stage card + today task floating === */
.hero-right {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
}

/* Stage badge card (dark slate with lime accent) */
.stage-card {
  position: relative;
  background: linear-gradient(160deg, rgba(255,255,255,0.04), rgba(255,255,255,0.01));
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 20px;
  padding: 20px 22px;
  -webkit-backdrop-filter: blur(8px);
  backdrop-filter: blur(8px);
  overflow: hidden;
}
.stage-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 16px;
  bottom: 16px;
  width: 3px;
  background: var(--color-sport-lime);
  border-radius: 0 3px 3px 0;
  box-shadow: var(--camp-lime-glow);
}

.stage-card-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}
.stage-card-eyebrow {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.28em;
  color: var(--color-sport-lime);
  text-transform: uppercase;
}
.stage-card-pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: var(--camp-lime-glow);
  animation: camp-glow 2.4s ease-in-out infinite;
}

.stage-card-name {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 4px;
  flex-wrap: wrap;
}
.stage-card-en {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: clamp(28px, 3.2vw, 38px);
  font-weight: 800;
  letter-spacing: -0.03em;
  color: var(--color-white-cloud);
  line-height: 1;
}
.stage-card-cn {
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.6);
}

.stage-card-phrase {
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: rgba(255, 255, 255, 0.65);
  line-height: 1.5;
  margin: 4px 0 14px;
}

.stage-card-foot {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 12px;
  border-top: 1px dashed rgba(255, 255, 255, 0.12);
}
.stage-card-foot-key {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.4);
}
.stage-card-foot-val {
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: var(--color-white-cloud);
  line-height: 1.45;
}

/* Today task floating (layered) */
.today-wrap {
  position: relative;
  cursor: pointer;
  outline: none;
  transition: transform 0.32s var(--ease-out-soft);
}
.today-wrap:hover { transform: translateY(-3px); }
.today-wrap:focus-visible {
  outline: 2px solid var(--color-sport-lime);
  outline-offset: 6px;
  border-radius: 18px;
}

.today-back {
  position: absolute;
  inset: 0;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.05);
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
  transition: transform 0.36s var(--ease-out-soft),
    opacity 0.36s var(--ease-out-soft);
}
.today-back-1 { transform: translate(-6px, 6px) rotate(-1.6deg); z-index: 1; opacity: 0.85; }
.today-back-2 { transform: translate(-12px, 12px) rotate(-3deg);  z-index: 0; opacity: 0.6; }
.today-back-3 { transform: translate(-18px, 18px) rotate(-4.6deg); z-index: -1; opacity: 0.35; }

.today-wrap:hover .today-back-1 { transform: translate(-12px, 10px) rotate(-2.8deg); }
.today-wrap:hover .today-back-2 { transform: translate(-22px, 18px) rotate(-5deg); }
.today-wrap:hover .today-back-3 { transform: translate(-32px, 26px) rotate(-7deg); opacity: 0.28; }

.today-front {
  position: relative;
  z-index: 2;
  background: var(--color-white-cloud);
  color: var(--color-ink-pure);
  border-radius: 16px;
  padding: 14px 16px 12px;
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: 0 20px 50px -18px rgba(0, 0, 0, 0.55);
  transition: transform 0.32s var(--ease-out-soft),
    box-shadow 0.32s var(--ease-out-soft);
}

.today-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.today-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.24em;
  color: var(--color-ink-pure);
  text-transform: uppercase;
}
.today-go {
  color: var(--color-text-muted);
}
.today-wrap:hover .today-go {
  color: var(--color-ink-pure);
  transform: translate(3px, -3px);
}

.today-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.today-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.today-idx {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: var(--color-ink-pure);
  background: var(--color-sport-lime);
  padding: 3px 5px;
  border-radius: 4px;
  margin-top: 2px;
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}
.today-text {
  font-family: var(--font-cn-display);
  font-size: 13px;
  line-height: 1.5;
  color: var(--color-ink-pure);
}

.today-foot {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid rgba(20, 20, 20, 0.06);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-family: var(--font-cn-display);
  font-size: 12px;
  color: var(--color-text-secondary);
}
.today-foot-go {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--color-ink-pure);
  font-weight: 600;
}

/* ===================== HUD (hero bottom) ===================== */
.hud {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  background: rgba(255, 255, 255, 0.02);
  padding: 20px clamp(0px, 2vw, 16px);
  margin: 0 calc(-1 * clamp(20px, calc(50vw - 580px), 60px));
  padding-left: clamp(20px, calc(50vw - 580px), 60px);
  padding-right: clamp(20px, calc(50vw - 580px), 60px);
}
.hud-col {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px 20px;
}
.hud-col-divider::before {
  content: '';
  position: absolute;
  left: 0;
  top: 14%;
  bottom: 14%;
  width: 1px;
  background: rgba(255, 255, 255, 0.08);
}
.hud-label {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.22em;
  color: rgba(255, 255, 255, 0.45);
  text-transform: uppercase;
}
.hud-label-accent { color: var(--color-sport-lime); }

.hud-value {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-cn-display);
  font-size: 18px;
  font-weight: 600;
  color: var(--color-white-cloud);
  line-height: 1;
}
.hud-baseline { align-items: baseline; }

.hud-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  line-height: 1;
  color: var(--color-white-cloud);
}
.hud-num-xl {
  font-size: 56px;
  color: var(--color-sport-lime);
}
.hud-num-unit {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.4);
  font-weight: 500;
  margin-left: 2px;
}
.hud-num-unit-accent { color: var(--color-sport-lime); opacity: 0.7; }

.hud-text-lg { font-family: var(--font-cn-display); font-size: 18px; font-weight: 600; }
.hud-text-warn { color: rgba(255, 255, 255, 0.7); }
.hud-text-muted { color: rgba(255, 255, 255, 0.3); font-size: 28px; font-weight: 700; }

.hud-ok { color: var(--color-sport-lime); }
.hud-warn-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--color-sport-blaze);
  box-shadow: 0 0 10px var(--color-sport-blaze);
  animation: camp-glow 1.6s ease-in-out infinite;
}

/* ============================================================
   MARQUEE STRIP
   ============================================================ */
.marquee-strip {
  width: 100vw;
  margin-left: calc(50% - 50vw);
  background: var(--camp-page-bg);
  border-bottom: 1px solid rgba(20, 20, 20, 0.05);
  padding: 22px 0;
  margin-bottom: clamp(28px, 4vw, 48px);
}
.marquee-strip .camp-marquee-item {
  color: var(--color-ink-pure);
}
.marquee-strip .camp-marquee-item-ghost {
  -webkit-text-stroke: 1.5px var(--color-ink-pure);
  color: transparent;
}

/* ============================================================
   STAGE TIMELINE SECTION
   ============================================================ */
.stage-section {
  position: relative;
  background: var(--camp-surface);
  border: 1px solid rgba(20, 20, 20, 0.05);
  border-radius: 24px;
  padding: clamp(22px, 3vw, 36px);
  margin-bottom: clamp(20px, 3vw, 32px);
  box-shadow: var(--shadow-tile-soft);
  overflow: hidden;
}
.stage-section::before {
  content: '';
  position: absolute;
  top: -50%;
  right: -10%;
  width: 70%;
  height: 220%;
  background: radial-gradient(
    closest-side,
    rgba(193, 242, 77, 0.1),
    transparent
  );
  pointer-events: none;
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: clamp(20px, 3vw, 28px);
  position: relative;
  z-index: 1;
}
.section-head-row {
  flex-wrap: wrap;
}
.section-head-text {
  flex: 1 1 auto;
  min-width: 0;
}

.section-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-text-muted);
  margin-bottom: 10px;
}

.section-title {
  font-size: clamp(22px, 2.4vw, 28px);
  color: var(--color-ink-pure);
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 0;
}
.section-title-sm {
  font-size: clamp(20px, 2.2vw, 24px);
  color: var(--color-ink-pure);
  margin: 0;
}

.stage-pill {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  padding: 6px 14px;
  border-radius: 999px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.01em;
}
.stage-pill-cn {
  font-family: var(--font-cn-display);
  font-weight: 500;
  font-size: 13px;
  opacity: 0.8;
}
.stage-pill-protect    { background: var(--color-stage-protect-bg);    color: var(--color-stage-protect); }
.stage-pill-recover    { background: var(--color-stage-recover-bg);    color: var(--color-stage-recover); }
.stage-pill-strengthen { background: var(--color-stage-strengthen-bg); color: var(--color-stage-strengthen); }
.stage-pill-return     { background: var(--color-stage-return-bg);     color: var(--color-stage-return); }

/* next criteria */
.next-criteria {
  background: var(--camp-page-bg);
  border: 1px solid rgba(20, 20, 20, 0.05);
  border-radius: 14px;
  padding: 12px 16px;
  max-width: 360px;
  flex-shrink: 0;
}
.next-criteria-label {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: var(--color-text-muted);
  margin-bottom: 8px;
}
.next-criteria-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.next-criteria-list li {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: var(--color-text-primary);
  line-height: 1.45;
}
.next-criteria-list .check {
  color: var(--color-sport-teal);
  flex-shrink: 0;
  font-weight: 800;
  margin-top: 1px;
}

.stage-timeline-wrap {
  position: relative;
  z-index: 1;
}

/* ============================================================
   ASSESSMENT BANNER (dark slate, sport)
   ============================================================ */
.assess-banner {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 18px 22px;
  background: var(--color-ink-pure);
  color: var(--color-white-cloud);
  border-radius: 20px;
  margin-bottom: clamp(24px, 3vw, 32px);
  cursor: pointer;
  transition: transform 0.22s var(--ease-out-soft),
    box-shadow 0.22s var(--ease-out-soft);
  box-shadow: var(--shadow-dark-tile);
}
.assess-banner:hover {
  transform: translateY(-2px);
  box-shadow: 0 30px 70px -18px rgba(0, 0, 0, 0.55);
}

.assess-banner-mark {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  flex-shrink: 0;
  padding-right: 16px;
  border-right: 1px solid rgba(255, 255, 255, 0.12);
}
.assess-banner-mark-en {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.24em;
  color: var(--color-sport-lime);
  text-transform: uppercase;
  line-height: 1;
}
.assess-banner-mark-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 28px;
  font-weight: 900;
  letter-spacing: -0.04em;
  color: var(--color-white-cloud);
  line-height: 1;
  margin-top: 4px;
  font-variant-numeric: tabular-nums;
}

.assess-banner-text {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.assess-banner-title {
  font-family: var(--font-cn-display);
  font-size: 17px;
  font-weight: 700;
}
.assess-banner-desc {
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: rgba(255, 255, 255, 0.6);
}
.assess-banner-cta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: var(--color-sport-lime);
  color: var(--color-ink-pure);
  padding: 10px 18px;
  border-radius: 999px;
  font-family: var(--font-cn-display);
  font-size: 14px;
  font-weight: 700;
  flex-shrink: 0;
}

/* ============================================================
   EDITORIAL GRID 2×2
   ============================================================ */
.grid-section {
  margin-bottom: clamp(24px, 3vw, 32px);
}

.editorial-grid {
  display: grid;
  grid-template-columns: 1.4fr 1fr 1fr;
  grid-template-rows: auto auto;
  gap: 16px;
}

.tile {
  border-radius: 22px;
  padding: 22px;
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  transition: transform 0.28s var(--ease-out-soft),
    box-shadow 0.28s var(--ease-out-soft),
    background 0.28s var(--ease-out-soft);
}

.tile-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.tile-eyebrow {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.24em;
  text-transform: uppercase;
  color: var(--color-text-muted);
}
.tile-eyebrow-light { color: rgba(255, 255, 255, 0.5); }

.tile-head-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.tile-corner-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 14px;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--color-text-muted);
  font-variant-numeric: tabular-nums;
}

/* === BIG DARK tile (streak, 2行高) === */
.tile-big-dark {
  grid-column: 1;
  grid-row: 1 / span 2;
  background: var(--camp-hero-dark);
  color: var(--color-white-cloud);
  border: 1px solid rgba(255, 255, 255, 0.05);
  box-shadow: var(--shadow-dark-tile);
  min-height: 280px;
}
.tile-big-dark:hover {
  transform: translateY(-4px);
  box-shadow: 0 36px 80px -18px rgba(0, 0, 0, 0.6);
}

.tile-live {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.22em;
  color: var(--color-sport-lime);
}
.tile-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: 0 0 8px var(--color-sport-lime);
  animation: camp-glow 2s ease-in-out infinite;
}

.tile-big-numwrap {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 8px;
}
.tile-big-num {
  font-size: clamp(96px, 11vw, 152px);
  color: var(--color-sport-lime);
  text-shadow: 0 0 40px rgba(193, 242, 77, 0.25);
}
.tile-big-unit {
  font-family: var(--font-cn-display);
  font-size: 20px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.5);
}
.tile-big-ghost {
  position: absolute;
  right: -8px;
  bottom: 0;
  font-size: clamp(72px, 9vw, 132px);
  color: transparent;
  -webkit-text-stroke: 1.2px rgba(255, 255, 255, 0.05);
  pointer-events: none;
  line-height: 1;
  white-space: nowrap;
  user-select: none;
}

.tile-big-foot {
  margin-top: auto;
  padding-top: 18px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  gap: 20px;
  align-items: stretch;
  position: relative;
  z-index: 1;
}
.tile-big-meta {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.tile-big-meta-k {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.2em;
  color: rgba(255, 255, 255, 0.4);
  text-transform: uppercase;
}
.tile-big-meta-v {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 22px;
  font-weight: 800;
  color: var(--color-white-cloud);
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
}
.tile-big-divider {
  width: 1px;
  background: rgba(255, 255, 255, 0.08);
  margin: 4px 0;
}

/* === CHECKIN dark CTA tile === */
.tile-checkin {
  grid-column: 2;
  grid-row: 1;
  background: var(--color-ink-pure);
  color: var(--color-white-cloud);
  border: 1px solid rgba(255, 255, 255, 0.04);
  box-shadow: var(--shadow-dark-tile);
  cursor: pointer;
  min-height: 180px;
}
.tile-checkin:hover {
  transform: translateY(-4px);
  background: var(--color-ink-rich);
  box-shadow: 0 30px 60px -16px rgba(0, 0, 0, 0.55);
}
.tile-checkin .tile-eyebrow { color: rgba(255, 255, 255, 0.5); }
.tile-checkin .tile-corner-num { color: rgba(255, 255, 255, 0.5); }
.tile-checkin-title {
  font-family: var(--font-cn-display);
  font-size: 22px;
  font-weight: 700;
  color: var(--color-white-cloud);
  margin: 10px 0 6px;
  line-height: 1.25;
}
.tile-checkin-desc {
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: rgba(255, 255, 255, 0.6);
  line-height: 1.5;
  margin: 0 0 auto;
}
.tile-checkin-cta {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin-top: 16px;
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 700;
  color: var(--color-sport-lime);
}
.tile-checkin-cta .camp-arrow {
  background: var(--color-sport-lime);
  color: var(--color-ink-pure);
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* === FEEDBACK glass tile === */
.tile-feedback {
  grid-column: 3;
  grid-row: 1;
  background: rgba(255, 255, 255, 0.7);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
  backdrop-filter: blur(16px) saturate(160%);
  border: 1px solid rgba(255, 255, 255, 0.75);
  box-shadow: 0 12px 30px -14px rgba(20, 20, 20, 0.2);
  cursor: pointer;
  min-height: 180px;
  color: var(--color-ink-pure);
}
.tile-feedback:hover {
  transform: translateY(-4px);
  background: var(--color-white-cloud);
  box-shadow: 0 20px 44px -14px rgba(20, 20, 20, 0.28);
}
.tile-feedback-title {
  font-family: var(--font-cn-display);
  font-size: 21px;
  font-weight: 700;
  color: var(--color-ink-pure);
  margin: 10px 0 6px;
}
.tile-feedback-desc {
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: var(--color-text-secondary);
  margin: 0 0 auto;
  line-height: 1.5;
}
.tile-feedback-cta {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 16px;
  font-family: var(--font-cn-display);
  font-size: 14px;
  font-weight: 700;
  color: var(--color-ink-pure);
}

/* === WIDE light tile === */
.tile-wide {
  grid-column: 2 / span 2;
  grid-row: 2;
  background: var(--camp-surface);
  border: 1px solid rgba(20, 20, 20, 0.05);
  box-shadow: var(--shadow-tile-soft);
  display: flex;
  flex-direction: row;
  padding: 0;
  overflow: hidden;
}
.tile-wide:hover { box-shadow: var(--shadow-tile-hover); transform: translateY(-2px); }

.tile-wide-col {
  flex: 1 1 50%;
  padding: 22px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  background: var(--camp-page-bg);
}
.tile-wide-numwrap {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 2px 0;
}
.tile-wide-num {
  font-size: clamp(52px, 6vw, 76px);
  color: var(--color-ink-pure);
}
.tile-wide-unit {
  font-family: var(--font-cn-display);
  font-size: 16px;
  font-weight: 500;
  color: var(--color-text-secondary);
}
.tile-wide-meta {
  font-family: var(--font-cn-display);
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-top: auto;
}
.tile-wide-meta strong {
  color: var(--color-ink-pure);
  font-weight: 700;
}

/* ============================================================
   MORE GRID
   ============================================================ */
.more-section { margin-bottom: clamp(24px, 3vw, 32px); }

.more-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.more-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  border-radius: 16px;
  background: var(--camp-surface);
  border: 1px solid rgba(20, 20, 20, 0.05);
  cursor: pointer;
  text-align: left;
  font-family: inherit;
  transition: transform 0.24s var(--ease-out-soft),
    border-color 0.24s var(--ease-out-soft),
    box-shadow 0.24s var(--ease-out-soft);
}
.more-card:hover {
  transform: translateY(-2px);
  border-color: rgba(20, 20, 20, 0.16);
  box-shadow: var(--shadow-tile-soft);
}

.more-card-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 22px;
  font-weight: 900;
  color: var(--color-ink-pure);
  letter-spacing: -0.04em;
  width: 32px;
  flex-shrink: 0;
  text-align: center;
}
.more-card-text {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.more-card-title {
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 700;
  color: var(--color-ink-pure);
}
.more-card-desc {
  font-family: var(--font-cn-display);
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.more-card-arrow { color: var(--color-text-muted); }

/* ============================================================
   FOOTER
   ============================================================ */
.dash-foot {
  font-family: var(--font-cn-display);
  font-size: 12px;
  color: var(--color-text-placeholder);
  text-align: center;
  line-height: 1.7;
  padding: 24px 0 12px;
  margin-top: 16px;
  border-top: 1px solid rgba(20, 20, 20, 0.06);
}

/* ============================================================
   RESPONSIVE
   ============================================================ */
@media (max-width: 1080px) {
  .hero-row {
    grid-template-columns: 1fr;
    gap: 24px;
  }
  .hero-divider {
    display: none;
  }
  .hero-right {
    flex-direction: row;
    gap: 12px;
  }
  .stage-card, .today-wrap {
    flex: 1 1 50%;
    min-width: 0;
  }

  .editorial-grid {
    grid-template-columns: 1fr 1fr;
  }
  .tile-big-dark { grid-column: 1 / span 2; grid-row: 1; min-height: 220px; }
  .tile-checkin  { grid-column: 1; grid-row: 2; }
  .tile-feedback { grid-column: 2; grid-row: 2; }
  .tile-wide     { grid-column: 1 / span 2; grid-row: 3; }

  .more-grid { grid-template-columns: 1fr 1fr; }
  .more-grid > :nth-child(3) { grid-column: 1 / span 2; }

  .section-head { flex-direction: column; }
  .next-criteria { max-width: 100%; width: 100%; }
}

@media (max-width: 768px) {
  .hero {
    margin-top: calc(-1 * var(--spacing-24));
    padding: 28px 16px 0;
  }
  .hero-mega { font-size: 38vw; bottom: 4%; opacity: 0.9; }
  .hero-top {
    gap: 8px;
    font-size: 10px;
    letter-spacing: 0.18em;
    margin-bottom: 24px;
  }
  .hero-title { font-size: clamp(42px, 11vw, 64px); }
  .hero-sub { font-size: 14px; }
  .hero-ctas { flex-direction: column; align-items: stretch; }
  .camp-cta-strong, .camp-cta-ghost {
    width: 100%;
    justify-content: center;
    padding: 16px 22px;
    min-height: 52px;
  }

  .hero-right { flex-direction: column; }

  /* HUD: 2x2 grid */
  .hud {
    grid-template-columns: 1fr 1fr;
    padding: 16px;
    margin: 0 -16px;
  }
  .hud-col { padding: 12px 14px; }
  .hud-col-divider::before { display: none; }
  .hud-col:nth-child(2n)::after {
    content: '';
    position: absolute;
    left: -1px;
    top: 12%;
    bottom: 12%;
    width: 1px;
    background: rgba(255, 255, 255, 0.08);
  }
  .hud-col:nth-child(n+3) {
    border-top: 1px solid rgba(255, 255, 255, 0.08);
  }
  .hud-num { font-size: 26px; }
  .hud-num-xl { font-size: 40px; }

  /* MARQUEE: smaller */
  .marquee-strip { padding: 16px 0; margin-bottom: 28px; }
  .camp-marquee-item { font-size: 26px; gap: 32px; }
  .camp-marquee-track { gap: 32px; }

  /* Editorial: 1 col */
  .editorial-grid { grid-template-columns: 1fr; }
  .tile-big-dark, .tile-checkin, .tile-feedback, .tile-wide {
    grid-column: 1;
  }
  .tile-big-dark { grid-row: 1; min-height: 200px; }
  .tile-checkin  { grid-row: 2; }
  .tile-feedback { grid-row: 3; }
  .tile-wide     { grid-row: 4; flex-direction: column; }

  .tile-big-num { font-size: 84px; }
  .tile-wide-num { font-size: 52px; }

  .more-grid { grid-template-columns: 1fr; }
  .more-grid > :nth-child(3) { grid-column: 1; }

  .stage-section { padding: 18px; }
  .assess-banner { flex-wrap: wrap; }
  .assess-banner-cta { width: 100%; justify-content: center; padding: 12px 0; }
}

@media (max-width: 420px) {
  .hero-title { font-size: 36px; }
  .hero-title-line2 { font-size: 0.78em; }
  .hud-num { font-size: 22px; }
  .hud-num-xl { font-size: 34px; }
  .tile-big-num { font-size: 64px; }
}

/* reduce motion */
@media (prefers-reduced-motion: reduce) {
  .today-wrap, .tile, .more-card,
  .camp-cta-strong, .camp-cta-ghost,
  .assess-banner,
  .today-back-1, .today-back-2, .today-back-3 {
    transition: none !important;
    animation: none !important;
  }
  .today-wrap:hover,
  .tile:hover, .more-card:hover,
  .camp-cta-strong:hover, .camp-cta-ghost:hover,
  .assess-banner:hover {
    transform: none !important;
  }
  .today-wrap:hover .today-back-1,
  .today-wrap:hover .today-back-2,
  .today-wrap:hover .today-back-3 {
    transform: translate(0, 0) rotate(0deg) !important;
  }
  .hero-live-dot, .stage-card-pulse, .tile-live-dot, .hud-warn-dot {
    animation: none !important;
  }
}
</style>
