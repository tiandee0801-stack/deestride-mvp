<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import {
  CheckCircle,
  ArrowRight,
  Sparkles,
  Video as VideoIcon
} from 'lucide-vue-next'
import CalendarView from '@/components/cards/CalendarView.vue'
import PainSlider from '@/components/form/PainSlider.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { useAuthStore } from '@/stores/auth'
import { getCheckins, createCheckin } from '@/api/checkins'
import { getUserStatus } from '@/api/users'
import { getOptionalUserId, requireUserId } from '@/utils/authUser'
import type { Checkin } from '@/api/types'
import { getStageGuidance, type Stage } from '@/utils/stageGuidance'

const authStore = useAuthStore()

const loading = ref(true)
const submitting = ref(false)
const checkins = ref<Checkin[]>([])
const todayCheckin = ref<Checkin | null>(null)
const selectedDateCheckin = ref<Checkin | null>(null)
const selectedDate = ref('')

const userStats = ref({
  consecutiveCheckins: 0,
  stageDays: 0
})

const painScore = ref(3)
const note = ref('')

/** 疼痛大数字抖动反馈（仅用 class 切换触发一次动画） */
const painNumBump = ref(false)
let painBumpTimer: ReturnType<typeof setTimeout> | null = null

const currentStage = computed<Stage>(
  () => (authStore.user?.currentStage || 'recover') as Stage
)
const stageInfo = computed(() => getStageGuidance(currentStage.value))

/** 与 Dashboard hero 竖条一致的阶段序号 01–04 */
const stageOrder = computed(
  () =>
    ({ protect: 1, recover: 2, strengthen: 3, return: 4 } as const)[
      currentStage.value
    ]
)

const calendarCheckins = computed(() =>
  checkins.value.map(c => ({
    date: c.checkinDate,
    painScore: c.painScore
  }))
)

/** HUD 中展示的疼痛分：已打卡用记录值，未打卡用当前滑杆 */
const hudPainDisplay = computed(() =>
  todayCheckin.value ? todayCheckin.value.painScore : painScore.value
)

const painState = computed(() => {
  const s = hudPainDisplay.value
  if (s >= 8) return { label: '偏高', cls: 'chk-pain-pill-high' }
  if (s >= 6) return { label: '注意', cls: 'chk-pain-pill-warn' }
  return { label: '可控', cls: 'chk-pain-pill-ok' }
})

const highPainNotice = computed(() =>
  painScore.value >= 8
    ? '今日疼痛偏高，建议降低训练强度并联系教练确认。'
    : ''
)

watch(painScore, () => {
  if (painBumpTimer) clearTimeout(painBumpTimer)
  painNumBump.value = true
  painBumpTimer = setTimeout(() => {
    painNumBump.value = false
    painBumpTimer = null
  }, 380)
})

function toDateOnly(value?: string) {
  if (!value) return ''
  return value.slice(0, 10)
}

function formatDateToYmd(value: string | Date): string {
  if (value instanceof Date) return localDateStr(value)
  if (typeof value === 'string' && value.length >= 10) return value.slice(0, 10)
  return localDateStr()
}

function resolveSubmitCheckinDate(): string {
  const raw = selectedDate.value
  if (!raw) return localDateStr()
  return formatDateToYmd(raw as string | Date)
}

function parseCheckinDateFromRow(row: Record<string, unknown>): string {
  const fromSnake = row.checkin_date
  if (typeof fromSnake === 'string' && fromSnake.trim()) {
    return fromSnake.slice(0, 10)
  }
  const fromCamel = row.checkinDate
  if (typeof fromCamel === 'string' && fromCamel.trim()) {
    return fromCamel.slice(0, 10)
  }
  const createdAt =
    typeof row.created_at === 'string'
      ? row.created_at
      : String(row.created_at ?? '')
  return toDateOnly(createdAt)
}

function activeCheckinDate(): string {
  return selectedDate.value || localDateStr()
}

function syncActiveCheckinState(mapped: Checkin[]) {
  const activeDate = activeCheckinDate()
  todayCheckin.value = mapped.find((c) => c.checkinDate === activeDate) || null
  if (selectedDate.value) {
    selectedDateCheckin.value =
      mapped.find((c) => c.checkinDate === selectedDate.value) || null
  } else {
    selectedDateCheckin.value = null
  }
  if (todayCheckin.value) {
    painScore.value = todayCheckin.value.painScore
  }
}

function mapRiskLevel(level?: string): Checkin['riskLevel'] {
  if (level === 'normal') return 'low'
  if (level === 'medium') return 'medium'
  if (level === 'high') return 'high'
  return 'low'
}

function mapBackendCheckin(row: Record<string, unknown>): Checkin {
  const checkinDate = parseCheckinDateFromRow(row)
  return {
    id: Number(row.id ?? 0),
    userId: Number(row.user_id ?? 0),
    painScore: Number(row.pain_score ?? 0),
    note: row.note != null ? String(row.note) : '',
    riskLevel: mapRiskLevel(row.risk_level != null ? String(row.risk_level) : undefined),
    checkinDate,
    checkin_date: checkinDate,
    createdAt:
      typeof row.created_at === 'string'
        ? row.created_at
        : String(row.created_at ?? ''),
    stage: (authStore.user?.currentStage || 'recover') as Checkin['stage']
  }
}

function localDateStr(date = new Date()): string {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

async function loadCheckins() {
  const userId = getOptionalUserId(authStore.user)
  if (!userId) {
    checkins.value = []
    syncActiveCheckinState([])
    return
  }
  const rows = await getCheckins({ user_id: userId })
  const list = Array.isArray(rows) ? rows : []
  const mapped = list.map((row) => mapBackendCheckin(row as Record<string, unknown>))
  checkins.value = mapped
  syncActiveCheckinState(mapped)
}

async function loadUserStats() {
  const userId = getOptionalUserId(authStore.user)
  if (!userId) {
    userStats.value = { consecutiveCheckins: 0, stageDays: 0 }
    return
  }
  const status = await getUserStatus()
  userStats.value = {
    consecutiveCheckins: status.consecutive_days ?? 0,
    stageDays: status.consecutive_days ?? 0
  }
}

onMounted(async () => {
  try {
    await loadCheckins()
    await loadUserStats()
  } finally {
    loading.value = false
  }
})

async function handleSubmit() {
  submitting.value = true
  try {
    const userId = requireUserId(authStore.user, '请先登录后再打卡')
    const trainingDay = (userStats.value.consecutiveCheckins || 0) + (todayCheckin.value ? 0 : 1)
    await createCheckin({
      user_id: userId,
      training_day: trainingDay,
      pain_score: painScore.value,
      note: note.value?.trim() || undefined,
      checkin_date: resolveSubmitCheckinDate()
    })
    await loadCheckins()
    await loadUserStats()
    note.value = ''
  } catch (e) {
    console.error('[CheckinView] createCheckin failed', e)
    alert('打卡提交失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}

function handleDateClick(date: string) {
  selectedDate.value = date
  syncActiveCheckinState(checkins.value)
}

function paneClass(score: number) {
  if (score >= 8) return 'chk-pain-pill-high'
  if (score >= 6) return 'chk-pain-pill-warn'
  return 'chk-pain-pill-ok'
}
</script>

<template>
  <div class="checkin-root checkin-page-v2">
    <!-- Hero 始终渲染：避免 loading 阶段整页只剩灰底白卡错觉 -->
    <section class="chk-hero camp-rise chk-rise-1" aria-labelledby="chk-title">
        <div
          class="chk-hero-bg"
          aria-hidden="true"
          style="background:linear-gradient(165deg,#0a0a0a 0%,#121212 42%,#050505 100%)"
        />
        <div
          class="chk-hero-spot"
          aria-hidden="true"
          style="background:radial-gradient(ellipse 85% 55% at 78% 18%,rgba(193,242,77,0.14),transparent 58%)"
        />
        <div class="chk-hero-inner">
        <span class="chk-ghost camp-mega-en" aria-hidden="true">
          {{ stageInfo.labelEn }}
        </span>

        <div class="chk-hero-top">
          <span class="chk-live" aria-hidden="true">
            <span class="chk-live-dot" />
            LIVE · CHECK-IN
          </span>
          <span class="chk-hero-sep">/</span>
          <span class="chk-hero-meta chk-hero-trainline">
            <span class="chk-hero-meta-en">TRAINING&nbsp;CAMP ·</span>
            <span class="chk-module-title-cn chk-module-title-cn--dark">
              训练第<strong class="chk-hero-day-inline">{{
                userStats.stageDays || 1
              }}</strong>天
            </span>
          </span>
          <span class="chk-hero-sep">/</span>
          <span class="chk-hero-meta chk-hero-phase-en">
            {{ stageInfo.labelEn }} PHASE
          </span>
        </div>

        <div class="chk-hero-row">
          <div class="chk-hero-left">
            <div class="chk-eyebrow">
              <span class="chk-eyebrow-bar" />
              CHECK-IN · 今日训练状态
            </div>
            <h1 id="chk-title" class="chk-title camp-mega-cn">
              今日<span class="chk-title-accent">打卡</span>
            </h1>
            <p class="chk-sub">
              记录疼痛与恢复感受，可选文字备注，帮助教练判断下一步节奏。
            </p>
          </div>

          <!-- 与首页 Hero 同款：荧光竖条 + STAGE 标记 -->
          <div class="chk-hero-divider chk-rise-d3" aria-hidden="true">
            <div class="chk-hero-divider-line camp-lime-bar" />
            <div class="chk-hero-divider-tag">
              <span class="chk-hero-divider-tag-en">STAGE</span>
              <span class="chk-hero-divider-tag-num">0{{ stageOrder }}</span>
              <span class="chk-hero-divider-tag-of">/ 04</span>
            </div>
          </div>

          <aside
            class="chk-status-card chk-lift"
            role="group"
            aria-label="打卡状态概要"
          >
            <div class="chk-status-card-glow" aria-hidden="true" />
            <div class="chk-status-head">
              <span class="chk-status-eyebrow">STATUS BOARD · 状态板</span>
              <span class="chk-status-pulse" aria-hidden="true" />
            </div>

            <div class="chk-status-body">
              <div class="chk-status-row">
                <span class="chk-status-k">今日状态</span>
                <span class="chk-status-v">
                  <template v-if="todayCheckin">
                    <CheckCircle :size="18" class="chk-hud-ok" />
                    <span>已打卡</span>
                  </template>
                  <template v-else>
                    <span class="chk-hud-warn-dot" />
                    <span class="chk-hud-muted">未打卡</span>
                  </template>
                </span>
              </div>

              <div class="chk-status-row">
                <span class="chk-status-k">当前阶段</span>
                <span class="chk-status-v chk-status-phase">
                  <span class="chk-status-en">{{ stageInfo.labelEn }}</span>
                  <span class="chk-status-cn">{{ stageInfo.label }}</span>
                </span>
              </div>

              <div class="chk-status-row">
                <span class="chk-status-k chk-status-k-lime">连续天数</span>
                <span class="chk-status-v chk-status-baseline">
                  <span class="chk-status-num-lime">{{
                    userStats.consecutiveCheckins
                  }}</span>
                  <span class="chk-status-unit">天</span>
                </span>
              </div>

              <div class="chk-status-row chk-status-row-last">
                <span class="chk-status-k">疼痛分</span>
                <span class="chk-status-v chk-status-baseline">
                  <span class="chk-status-num-pain">{{ hudPainDisplay }}</span>
                  <span class="chk-status-unit">/ 10</span>
                  <span class="chk-hud-pill" :class="painState.cls">
                    {{ painState.label }}
                  </span>
                </span>
              </div>
            </div>
          </aside>
        </div>
        </div>
    </section>

    <LoadingSkeleton v-if="loading" type="card" class="chk-body-skeleton" />

    <template v-else>
      <!-- ============ 已打卡 ============ -->
      <template v-if="todayCheckin">
        <section class="chk-done-block camp-rise chk-rise-2">
          <div class="chk-done-card brand-card-glass chk-lift">
            <div class="chk-done-row">
              <CheckCircle :size="24" class="chk-done-icon" />
              <div>
                <span class="chk-done-eyebrow">DONE · 今日已记录</span>
                <h2 class="chk-done-title">打卡完成</h2>
                <p class="chk-done-desc">
                  疼痛分 <strong>{{ todayCheckin.painScore }}</strong> / 10 ·
                  {{ todayCheckin.checkinDate }}
                </p>
                <p v-if="todayCheckin.note" class="chk-done-note">
                  {{ todayCheckin.note }}
                </p>
              </div>
            </div>
            <p class="chk-done-hint">
              <Sparkles :size="14" />
              明天再来打卡，保持训练节奏。
            </p>
          </div>
        </section>
      </template>

      <!-- ============ 表单两栏 ============ -->
      <form
        v-else
        class="chk-form-grid camp-rise chk-rise-2"
        @submit.prevent="handleSubmit"
      >
        <!-- 左：黑色疼痛数据面板 -->
        <div class="chk-col chk-col-left">
          <div class="chk-pain-card chk-lift">
            <div class="chk-pain-card-head">
              <span class="chk-pain-eyebrow">
                <span class="chk-live-dot sm" aria-hidden="true" />
                <span class="chk-pain-eyebrow-en">PAIN PANEL</span>
                <span class="chk-pain-eyebrow-sep" aria-hidden="true">·</span>
                <span class="chk-pain-eyebrow-cn">疼痛数据</span>
              </span>
              <span class="chk-pain-scale">0 — 10</span>
            </div>

            <div class="chk-pain-numrow">
              <span
                class="chk-pain-bignum camp-mega-num"
                :class="{ 'is-bump': painNumBump }"
              >
                {{ painScore }}
              </span>
              <span class="chk-pain-slash">/</span>
              <span class="chk-pain-ten">10</span>
            </div>

            <div class="chk-slider-wrap">
              <PainSlider v-model="painScore" :show-labels="true" />
            </div>

            <div class="chk-pain-ruler" aria-hidden="true">
              <div
                v-for="n in 11"
                :key="n"
                class="chk-pain-ruler-slot"
              >
                <span class="chk-pain-ruler-tick" />
                <span class="chk-pain-ruler-num">{{ n - 1 }}</span>
              </div>
            </div>

            <p v-if="highPainNotice" class="chk-notice">
              {{ highPainNotice }}
            </p>
          </div>

          <!-- 桌面：左侧下放日历辅助（训练节奏） -->
          <section class="chk-calendar-pane brand-card chk-lift">
            <div class="chk-cal-heading chk-cal-eyebrow chk-pain-eyebrow">
              <span class="chk-pain-eyebrow-en">CALENDAR</span>
              <span class="chk-pain-eyebrow-sep" aria-hidden="true">·</span>
              <span class="chk-pain-eyebrow-cn">打卡日历</span>
            </div>
            <CalendarView
              :checkins="calendarCheckins"
              class="chk-calendar-inner"
              @date-click="handleDateClick"
              @month-change="selectedDateCheckin = null; selectedDate = ''"
            />
          </section>
        </div>

        <!-- 右：今日感受 + 视频占位 + 提交 -->
        <div class="chk-col chk-col-right">
          <div class="chk-note-card brand-card chk-lift">
            <span class="brand-section-eyebrow">NOTE · 今日感受</span>
            <h2 class="chk-note-title">今日感受</h2>
            <p class="chk-note-sub">
              可以记录疼痛位置、肿胀、训练后反应。
            </p>
            <textarea
              v-model="note"
              class="chk-textarea"
              rows="5"
              placeholder="例如：单脚站立后内侧有点酸、训练后冰敷了 15 分钟……"
            />
          </div>

          <div class="chk-media-card chk-lift" aria-label="训练素材占位说明">
            <div class="chk-media-iconbox" aria-hidden="true">
              <VideoIcon :size="22" />
            </div>
            <div class="chk-media-copy">
              <span class="chk-media-title">训练素材（可选）</span>
              <p class="chk-media-body">
                若想补充视频记录，需等产品侧接入后再使用。本次打卡<strong>只会保存疼痛分与文字备注</strong>。
              </p>
              <p class="chk-media-tip">
                此处为训练素材占位区，不是正式上传入口。
              </p>
            </div>
          </div>

          <div class="chk-submit-row">
            <button
              type="submit"
              class="camp-cta-strong camp-arrow-host chk-submit"
              :disabled="submitting"
            >
              <span>{{ submitting ? '提交中…' : '确认打卡' }}</span>
              <span class="cta-arrow camp-arrow">
                <ArrowRight :size="20" />
              </span>
            </button>
          </div>
        </div>
      </form>

      <!-- 已打卡时：日历全宽 -->
      <section
        v-if="todayCheckin"
        class="chk-calendar-full camp-rise chk-rise-3"
      >
        <div class="brand-card chk-lift">
          <div class="chk-cal-heading chk-pain-eyebrow">
            <span class="chk-pain-eyebrow-en">CALENDAR</span>
            <span class="chk-pain-eyebrow-sep" aria-hidden="true">·</span>
            <span class="chk-pain-eyebrow-cn">打卡日历</span>
          </div>
          <CalendarView
            :checkins="calendarCheckins"
            class="chk-calendar-inner"
            @date-click="handleDateClick"
            @month-change="selectedDateCheckin = null; selectedDate = ''"
          />
        </div>
      </section>

      <!-- 点选日期摘要 -->
      <section
        v-if="selectedDate && !loading"
        class="chk-date-pop camp-rise chk-rise-3"
      >
        <div class="brand-card-sm brand-card chk-lift">
          <template v-if="selectedDateCheckin">
            <div class="chk-date-row">
              <span class="brand-section-eyebrow">
                RECORD · {{ selectedDateCheckin.checkinDate }}
              </span>
              <span
                class="brand-status-chip"
                :class="paneClass(selectedDateCheckin.painScore)"
              >
                疼痛 {{ selectedDateCheckin.painScore }} / 10
              </span>
            </div>
            <p v-if="selectedDateCheckin.note" class="chk-date-note">
              {{ selectedDateCheckin.note }}
            </p>
          </template>
          <p v-else class="chk-date-empty">{{ selectedDate }} 暂无打卡</p>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
/* ============ page root & entrance ============ */
.checkin-root {
  width: 100%;
  padding-top: var(--spacing-24);
  overflow-x: hidden;
}

.chk-body-skeleton {
  margin-top: clamp(12px, 2vw, 24px);
  max-width: 720px;
}

.chk-rise-1 {
  opacity: 0;
  animation: chk-fade-up 0.65s var(--ease-out-soft) forwards;
}
.chk-rise-2 {
  opacity: 0;
  animation: chk-fade-up 0.65s var(--ease-out-soft) 0.12s forwards;
}
.chk-rise-3 {
  opacity: 0;
  animation: chk-fade-up 0.65s var(--ease-out-soft) 0.22s forwards;
}

@keyframes chk-fade-up {
  from {
    opacity: 0;
    transform: translate3d(0, 16px, 0);
  }
  to {
    opacity: 1;
    /* 保留 Z 分量，避免与 .chk-hero 的圆角裁切/合成层在动画结束后被冲掉 */
    transform: translate3d(0, 0, 0.01px);
  }
}

@keyframes chk-pain-bump {
  0%   { transform: scale(1.06); }
  100% { transform: scale(1); }
}

/* ============ HERO：与主内容同宽、四角圆角、背景层继承圆角 ============ */
.chk-hero {
  --hero-radius: 22px;
  position: relative;
  width: 100%;
  max-width: 100%;
  margin-left: auto;
  margin-right: auto;
  margin-top: 0;
  margin-bottom: clamp(16px, 2vw, 28px);
  padding: clamp(30px, 4.6vw, 52px) clamp(16px, 2.2vw, 28px)
    clamp(28px, 4.2vw, 48px);
  color: var(--color-white-cloud);
  background: transparent;
  border-radius: var(--hero-radius);
  overflow: hidden;
  box-shadow: 0 24px 48px -28px rgba(0, 0, 0, 0.45);
}

/* 内容略缩小；垂直方向略居中，减轻贴顶感 */
.chk-hero-inner {
  position: relative;
  z-index: 2;
  transform: scale(0.94);
  transform-origin: center center;
  padding-top: clamp(4px, 1vw, 12px);
  padding-bottom: clamp(2px, 0.6vw, 8px);
}

.chk-hero-bg {
  position: absolute;
  inset: 0;
  border-radius: var(--hero-radius);
  overflow: hidden;
  background: var(--camp-hero-dark);
  z-index: 0;
}
.chk-hero-spot {
  position: absolute;
  inset: 0;
  border-radius: var(--hero-radius);
  overflow: hidden;
  background: var(--camp-hero-spot);
  z-index: 0;
  pointer-events: none;
}
.chk-hero::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: var(--hero-radius);
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.07) 0%,
    transparent 38%
  );
  z-index: 1;
  pointer-events: none;
}

.chk-ghost {
  position: absolute;
  right: -2%;
  bottom: 4%;
  max-width: 100%;
  font-size: clamp(88px, 16vw, 200px);
  color: transparent;
  -webkit-text-stroke: 1.2px rgba(255, 255, 255, 0.04);
  pointer-events: none;
  user-select: none;
  z-index: 0;
  line-height: 1;
  letter-spacing: -0.06em;
}

.chk-hero-top {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.52);
  margin-bottom: clamp(18px, 2.8vw, 28px);
}
.chk-live {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--color-sport-lime);
}
.chk-live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: 0 0 8px var(--color-sport-lime);
  animation: camp-glow 2s ease-in-out infinite;
}
.chk-live-dot.sm {
  width: 5px;
  height: 5px;
}
.chk-hero-sep { color: rgba(255, 255, 255, 0.22); }
.chk-hero-meta {
  font-family: var(--font-cn-display);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.06em;
  text-transform: none;
  color: rgba(255, 255, 255, 0.58);
}

/* 「训练第 N 天」与日历/疼痛模块中文标题同级 */
.chk-hero-trainline {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px 10px;
}
.chk-hero-meta-en {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.52);
}
.chk-module-title-cn {
  font-family: var(--font-cn-display);
  font-size: clamp(18px, 1.45vw, 20px);
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.25;
}
.chk-module-title-cn--dark {
  color: var(--color-sport-lime);
}
.chk-hero-day-inline {
  font-variant-numeric: tabular-nums;
  margin: 0 0.12em;
  color: #ecfccb;
  font-weight: 900;
}
.chk-hero-phase-en {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--color-white-cloud);
}

.chk-hero-row {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) auto minmax(280px, 0.95fr);
  gap: clamp(20px, 3vw, 48px);
  align-items: stretch;
  padding-bottom: clamp(8px, 1.2vw, 16px);
}

/* 中间：荧光竖条（复用全局 .camp-lime-bar） */
.chk-hero-divider {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: stretch;
  width: 84px;
  flex-shrink: 0;
}
.chk-hero-divider-line {
  flex: 1;
  width: 4px;
  min-height: 120px;
}
.chk-hero-divider-tag {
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
.chk-hero-divider-tag-num {
  color: var(--color-white-cloud);
  font-size: 14px;
  font-weight: 900;
  letter-spacing: -0.02em;
}
.chk-hero-divider-tag-of {
  color: rgba(255, 255, 255, 0.4);
  font-size: 11px;
  font-weight: 600;
}

.chk-hero-left {
  max-width: 720px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: clamp(12px, 2vw, 20px);
}

/* 右侧状态板（对齐 Dashboard stage-card） */
.chk-status-card {
  position: relative;
  border-radius: 20px;
  padding: 20px 22px 18px;
  background: linear-gradient(
    160deg,
    rgba(255, 255, 255, 0.06),
    rgba(255, 255, 255, 0.02)
  );
  border: 1px solid rgba(255, 255, 255, 0.1);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  overflow: hidden;
  box-shadow: 0 24px 48px -28px rgba(0, 0, 0, 0.65);
}
.chk-status-card::before {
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
.chk-status-card-glow {
  position: absolute;
  top: -40%;
  right: -25%;
  width: 70%;
  height: 120%;
  background: radial-gradient(
    closest-side,
    rgba(193, 242, 77, 0.14),
    transparent
  );
  pointer-events: none;
}
.chk-status-head {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.chk-status-eyebrow {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.26em;
  color: var(--color-sport-lime);
  text-transform: uppercase;
}
.chk-status-pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: var(--camp-lime-glow);
  animation: camp-glow 2.4s ease-in-out infinite;
}
.chk-status-body {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 0;
}
.chk-status-row {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 12px 14px;
  align-items: center;
  padding: 12px 0;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}
.chk-status-row:first-of-type {
  border-top: none;
  padding-top: 0;
}
.chk-status-row-last {
  padding-bottom: 2px;
}
.chk-status-k {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.42);
}
.chk-status-k-lime {
  color: var(--color-sport-lime);
}
.chk-status-v {
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 600;
  color: var(--color-white-cloud);
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}
.chk-status-baseline {
  align-items: baseline;
}
.chk-status-phase {
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
.chk-status-en {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: clamp(22px, 2.5vw, 30px);
  font-weight: 800;
  letter-spacing: 0.04em;
  line-height: 1;
  color: var(--color-white-cloud);
}
.chk-status-cn {
  font-size: 13px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.62);
}
.chk-status-num-lime {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: var(--color-sport-lime);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}
.chk-status-num-pain {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}
.chk-status-unit {
  font-size: 13px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.45);
}

.chk-eyebrow {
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
.chk-eyebrow-bar {
  width: 24px;
  height: 1.5px;
  background: var(--color-sport-lime);
  border-radius: 2px;
  flex-shrink: 0;
}

.chk-title {
  margin: 0;
  font-size: clamp(48px, 9.2vw, 112px);
  font-weight: 800;
  letter-spacing: -0.04em;
  line-height: 0.96;
  text-wrap: balance;
  color: var(--color-white-cloud);
}
.chk-title-accent {
  position: relative;
  display: inline-block;
  color: var(--color-ink-pure);
  padding: 0 0.14em;
  margin: 0 0.02em;
  background: var(--color-sport-lime);
  border-radius: 6px;
  transform: skewX(-6deg);
  box-shadow: 0 0 24px rgba(193, 242, 77, 0.4);
}

.chk-sub {
  margin: clamp(10px, 1.5vw, 16px) 0 0;
  font-family: var(--font-cn-display);
  font-size: clamp(15px, 1.3vw, 17px);
  line-height: 1.6;
  color: rgba(255, 255, 255, 0.7);
  max-width: 480px;
}

/* 状态板 / 日期芯片复用 */
.chk-hud-ok { color: var(--color-sport-lime); flex-shrink: 0; }
.chk-hud-muted { opacity: 0.85; }
.chk-hud-warn-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-sport-blaze);
  box-shadow: 0 0 8px var(--color-sport-blaze);
  animation: camp-glow 1.8s ease-in-out infinite;
}
.chk-hud-pill {
  font-family: var(--font-cn-display);
  font-size: 11px;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 999px;
  margin-left: 4px;
}
.chk-pain-pill-ok {
  background: rgba(193, 242, 77, 0.15);
  color: var(--color-sport-lime);
}
.chk-pain-pill-warn {
  background: rgba(255, 106, 61, 0.2);
  color: #ffb8a6;
}
.chk-pain-pill-high {
  background: var(--color-sport-lime);
  color: var(--color-ink-pure);
}

/* ============ 两栏表单 ============ */
.chk-form-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  gap: clamp(16px, 2.4vw, 28px);
  align-items: start;
  margin-bottom: clamp(16px, 2vw, 24px);
}

.chk-col {
  display: flex;
  flex-direction: column;
  gap: clamp(14px, 2vw, 20px);
  min-width: 0;
}

/* lift */
.chk-lift {
  transition: transform 0.24s var(--ease-out-soft),
    box-shadow 0.24s var(--ease-out-soft);
}
.chk-lift:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-tile-hover);
}

.chk-status-card.chk-lift:hover {
  box-shadow: 0 28px 56px -24px rgba(0, 0, 0, 0.75),
    0 0 0 1px rgba(193, 242, 77, 0.12);
}

/* 黑色疼痛卡 */
.chk-pain-card {
  position: relative;
  background: var(--camp-hero-dark);
  color: var(--color-white-cloud);
  border-radius: 22px;
  padding: clamp(22px, 3vw, 32px);
  border: 1px solid rgba(255, 255, 255, 0.06);
  box-shadow: var(--shadow-dark-tile);
  overflow: hidden;
}
.chk-pain-card::after {
  content: '';
  position: absolute;
  top: -30%;
  right: -20%;
  width: 55%;
  height: 160%;
  background: radial-gradient(
    closest-side,
    rgba(193, 242, 77, 0.12),
    transparent
  );
  pointer-events: none;
}
.chk-pain-card-head {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 10px 16px;
  margin-bottom: 10px;
}
.chk-pain-eyebrow {
  display: inline-flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 10px;
  min-width: 0;
}
.chk-pain-eyebrow-en {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: var(--color-sport-lime);
}
.chk-pain-eyebrow-sep {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  color: rgba(255, 255, 255, 0.35);
  letter-spacing: 0.12em;
}
.chk-pain-eyebrow-cn {
  font-family: var(--font-cn-display);
  font-size: clamp(16px, 1.35vw, 18px);
  font-weight: 800;
  letter-spacing: 0.04em;
  color: var(--color-sport-lime);
}
.chk-pain-scale {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  color: rgba(255, 255, 255, 0.45);
}

.chk-pain-numrow {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin: 8px 0 20px;
}
.chk-pain-bignum {
  font-size: clamp(56px, 9vw, 96px);
  color: var(--color-sport-lime);
  line-height: 1;
  text-shadow: 0 0 40px rgba(193, 242, 77, 0.25);
}
.chk-pain-bignum.is-bump {
  animation: chk-pain-bump 0.36s var(--ease-out-soft);
}
.chk-pain-slash {
  font-size: clamp(32px, 5vw, 48px);
  font-weight: 600;
  color: rgba(255, 255, 255, 0.35);
  margin: 0 2px;
}
.chk-pain-ten {
  font-size: clamp(28px, 4vw, 40px);
  font-weight: 700;
  color: rgba(255, 255, 255, 0.5);
}

.chk-slider-wrap {
  position: relative;
  z-index: 1;
}
/* PainSlider：轨道低/中/高分段色 + 荧光绿圆钮（不改 PainSlider.vue） */
.chk-slider-wrap :deep(.pain-slider) { padding: 4px 0 0; }
.chk-slider-wrap :deep(.slider-header) { display: none; }
.chk-slider-wrap :deep(.slider-risk-message) { display: none; }
/* 0–3 青绿、4–6 黄橙、7–10 红（按轨道百分比） */
.chk-slider-wrap :deep(.slider-input) {
  height: 8px;
  border-radius: 999px;
  border: none;
  background: linear-gradient(
    to right,
    #0f766e 0%,
    #22c55e 12%,
    #14b8a6 30%,
    #fbbf24 30%,
    #f97316 48%,
    #ea580c 60%,
    #ef4444 60%,
    #991b1b 100%
  );
}
/* 压过 PainSlider 内按档位着色的 thumb */
.chk-slider-wrap :deep(.slider-low .slider-input::-webkit-slider-thumb),
.chk-slider-wrap :deep(.slider-medium .slider-input::-webkit-slider-thumb),
.chk-slider-wrap :deep(.slider-high .slider-input::-webkit-slider-thumb) {
  width: 30px;
  height: 30px;
  background: var(--color-ink-pure);
  border: 3px solid var(--color-sport-lime);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35),
    0 0 0 4px rgba(193, 242, 77, 0.25);
}
.chk-slider-wrap :deep(.slider-input:focus-visible) {
  outline: none;
}
.chk-slider-wrap :deep(.slider-low .slider-input:focus-visible::-webkit-slider-thumb),
.chk-slider-wrap :deep(.slider-medium .slider-input:focus-visible::-webkit-slider-thumb),
.chk-slider-wrap :deep(.slider-high .slider-input:focus-visible::-webkit-slider-thumb) {
  box-shadow: 0 0 0 4px rgba(193, 242, 77, 0.55),
    0 0 18px rgba(193, 242, 77, 0.5),
    0 6px 18px rgba(0, 0, 0, 0.35);
}
.chk-slider-wrap :deep(.slider-low .slider-input::-moz-range-thumb),
.chk-slider-wrap :deep(.slider-medium .slider-input::-moz-range-thumb),
.chk-slider-wrap :deep(.slider-high .slider-input::-moz-range-thumb) {
  width: 30px;
  height: 30px;
  background: var(--color-ink-pure);
  border: 3px solid var(--color-sport-lime);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35),
    0 0 0 4px rgba(193, 242, 77, 0.25);
}
.chk-slider-wrap :deep(.slider-input::-moz-range-track) {
  height: 8px;
  border-radius: 999px;
  background: linear-gradient(
    to right,
    #0f766e 0%,
    #22c55e 12%,
    #14b8a6 30%,
    #fbbf24 30%,
    #f97316 48%,
    #ea580c 60%,
    #ef4444 60%,
    #991b1b 100%
  );
  border: none;
}
.chk-slider-wrap :deep(.slider-input::-moz-range-progress) {
  height: 8px;
  border-radius: 999px;
  background: transparent;
}

.chk-slider-wrap :deep(.slider-labels) {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.5);
  margin-top: 12px;
}

/* 0–10 刻度尺（数据面板感） */
.chk-pain-ruler {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-top: 14px;
  padding: 0 2px;
  gap: 0;
}
.chk-pain-ruler-slot {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
}
.chk-pain-ruler-tick {
  width: 1px;
  height: 7px;
  border-radius: 1px;
  background: rgba(255, 255, 255, 0.28);
}
.chk-pain-ruler-slot:first-child .chk-pain-ruler-tick,
.chk-pain-ruler-slot:last-child .chk-pain-ruler-tick {
  height: 11px;
  background: rgba(255, 255, 255, 0.5);
}
.chk-pain-ruler-num {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: clamp(7px, 1.35vw, 9px);
  font-weight: 700;
  letter-spacing: 0.02em;
  color: rgba(255, 255, 255, 0.4);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.chk-notice {
  position: relative;
  z-index: 1;
  margin: 18px 0 0;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.08);
  font-family: var(--font-cn-display);
  font-size: 14px;
  line-height: 1.55;
  color: rgba(255, 255, 255, 0.88);
}

/* 日历辅区 */
.chk-calendar-pane {
  background: var(--camp-surface, #fff);
}
.chk-cal-eyebrow { margin-bottom: 8px; }

.chk-cal-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px 12px;
  margin-bottom: 8px;
}
/* 浅色卡上复用 .chk-pain-eyebrow-*：中间点用绿系，避免白底上沿用半透明白 */
.chk-cal-heading.chk-pain-eyebrow .chk-pain-eyebrow-sep {
  color: rgba(22, 163, 74, 0.42);
}
.chk-calendar-inner :deep(.calendar-view) {
  background: transparent;
  padding-top: 4px;
}
.chk-calendar-inner :deep(.calendar-day.has-checkin) {
  background: var(--color-ink-pure);
  color: var(--color-sport-lime);
}
.chk-calendar-inner :deep(.calendar-day.high-risk) {
  background: var(--color-sport-blaze);
  color: #fff;
}
.chk-calendar-inner :deep(.calendar-day.selected) {
  outline-color: var(--color-sport-lime);
}

/* 右侧：今日感受 */
.chk-note-card {
  background: var(--camp-surface, #fff);
}
.chk-note-title {
  margin: 6px 0 4px;
  font-family: var(--font-cn-display);
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--color-ink-pure);
}
.chk-note-sub {
  margin: 0 0 14px;
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: var(--color-text-secondary);
  line-height: 1.5;
}
.chk-textarea {
  width: 100%;
  font-family: var(--font-cn-display);
  font-size: 14px;
  line-height: 1.55;
  color: var(--color-ink-pure);
  background: rgba(20, 20, 20, 0.02);
  border: 1.5px solid rgba(20, 20, 20, 0.08);
  border-radius: 16px;
  padding: 14px 16px;
  resize: vertical;
  min-height: 120px;
  outline: none;
  transition: border-color 0.22s var(--ease-out-soft),
    box-shadow 0.22s var(--ease-out-soft);
}
.chk-textarea::placeholder {
  color: var(--color-text-placeholder);
}
.chk-textarea:hover {
  border-color: rgba(20, 20, 20, 0.16);
}
.chk-textarea:focus {
  border-color: var(--color-ink-pure);
  box-shadow: 0 0 0 3px rgba(193, 242, 77, 0.45);
}

/* 视频占位卡 */
.chk-media-card {
  display: flex;
  gap: 16px;
  padding: 18px 20px;
  border-radius: 20px;
  border: 1.5px dashed rgba(20, 20, 20, 0.18);
  background: rgba(255, 255, 255, 0.65);
  -webkit-backdrop-filter: blur(12px);
          backdrop-filter: blur(12px);
}
.chk-media-iconbox {
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--color-sport-lime);
  color: var(--color-ink-pure);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 20px rgba(193, 242, 77, 0.35);
}
.chk-media-title {
  font-family: var(--font-cn-display);
  font-size: 15px;
  font-weight: 800;
  color: var(--color-ink-pure);
  display: block;
  margin-bottom: 6px;
}
.chk-media-body,
.chk-media-tip {
  font-family: var(--font-cn-display);
  font-size: 13px;
  line-height: 1.55;
  color: var(--color-text-secondary);
  margin: 0 0 8px;
}
.chk-media-tip {
  margin-bottom: 0;
  font-size: 12px;
  color: var(--color-text-muted);
}

.chk-submit-row {
  padding-top: 4px;
}
.chk-submit {
  width: 100%;
  justify-content: center;
  min-height: 56px;
  padding: 16px 24px;
  background: var(--color-ink-pure);
  color: var(--color-white-cloud);
}
.chk-submit:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none !important;
}
.cta-arrow {
  background: var(--color-sport-lime);
  color: var(--color-ink-pure);
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

/* 已打卡 */
.chk-done-block { margin-bottom: 20px; }
.chk-done-card {
  padding: clamp(22px, 3vw, 32px);
}
.chk-done-row {
  display: flex;
  gap: 18px;
  align-items: flex-start;
}
.chk-done-icon {
  color: var(--color-sport-teal);
  flex-shrink: 0;
}
.chk-done-eyebrow {
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.22em;
  color: var(--color-text-muted);
}
.chk-done-title {
  margin: 6px 0 6px;
  font-family: var(--font-cn-display);
  font-size: 24px;
  font-weight: 800;
  color: var(--color-ink-pure);
}
.chk-done-desc {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: 14px;
  color: var(--color-text-secondary);
}
.chk-done-note {
  margin: 12px 0 0;
  padding: 12px 14px;
  background: rgba(20, 20, 20, 0.04);
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.55;
  color: var(--color-text-primary);
}
.chk-done-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 18px 0 0;
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: var(--color-text-secondary);
}

/* 日历全宽 */
.chk-calendar-full {
  margin-bottom: 16px;
}

/* 日期弹层 */
.chk-date-pop { margin-top: 8px; }
.chk-date-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.chk-date-note {
  margin: 10px 0 0;
  font-size: 14px;
  line-height: 1.55;
  color: var(--color-text-primary);
}
.chk-date-empty {
  margin: 0;
  text-align: center;
  font-size: 13px;
  color: var(--color-text-placeholder);
  padding: 8px 0;
}

.brand-status-chip.chk-pain-pill-warn {
  background: rgba(255, 106, 61, 0.12);
  color: var(--color-sport-blaze);
}
.brand-status-chip.chk-pain-pill-high {
  background: var(--color-ink-pure);
  color: var(--color-sport-lime);
}
.brand-status-chip.chk-pain-pill-ok {
  background: rgba(14, 165, 160, 0.12);
  color: var(--color-sport-teal);
}

/* ============ responsive ============ */
@media (max-width: 1080px) {
  .chk-hero-row {
    grid-template-columns: 1fr;
    gap: 24px;
    padding-bottom: clamp(20px, 3vw, 36px);
  }
  .chk-hero-divider {
    display: none;
  }
}

@media (max-width: 1024px) {
  .chk-form-grid {
    grid-template-columns: 1fr;
  }
  .chk-hero {
    --hero-radius: 18px;
    max-width: 100%;
  }
}

@media (max-width: 768px) {
  .chk-hero {
    --hero-radius: 16px;
    margin-top: calc(-1 * var(--spacing-16));
    padding: clamp(22px, 4vw, 28px) clamp(12px, 3.5vw, 16px)
      clamp(20px, 3.5vw, 26px);
  }
  .chk-hero-inner {
    transform: scale(0.96);
  }
}

@media (max-width: 960px) {
  .chk-status-card {
    max-width: 100%;
  }
  .chk-status-num-lime,
  .chk-status-num-pain {
    font-size: 28px;
  }
}

@media (max-width: 640px) {
  .chk-title {
    font-size: clamp(38px, 11vw, 56px);
  }
  .chk-hero-top {
    font-size: 10px;
    letter-spacing: 0.14em;
    gap: 8px;
  }
  .chk-status-row {
    grid-template-columns: 76px minmax(0, 1fr);
    padding: 10px 0;
  }
  .chk-pain-bignum { font-size: 52px; }
  .chk-submit {
    min-height: 52px;
    padding: 16px 22px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .chk-hero-inner {
    transform: none;
  }
  .chk-rise-1,
  .chk-rise-2,
  .chk-rise-3 {
    opacity: 1;
    animation: none;
    transform: none;
  }
  .chk-lift:hover {
    transform: none;
  }
  .chk-pain-bignum.is-bump {
    animation: none;
  }
  .chk-live-dot,
  .chk-hud-warn-dot,
  .chk-status-pulse {
    animation: none !important;
  }
  .camp-arrow-host:hover .camp-arrow {
    transform: none;
  }
}
</style>
