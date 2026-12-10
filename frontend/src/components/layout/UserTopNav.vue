<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { getCoachReplies } from '@/api/coachReplies'
import { getOptionalUserId } from '@/utils/authUser'
import {
  countUnreadCoachFeedback,
  formatCoachFeedbackUnreadBadge
} from '@/utils/coachFeedbackUnread'
import {
  Home,
  ClipboardList,
  FileText,
  MessageCircle,
  CheckCircle
} from 'lucide-vue-next'

const route = useRoute()
const authStore = useAuthStore()

const coachFeedbackUnread = ref(0)
const coachFeedbackUnreadLabel = computed(() =>
  formatCoachFeedbackUnreadBadge(coachFeedbackUnread.value)
)

const username = computed(() => authStore.user?.username || '同学')
const userInitial = computed(() => {
  const name = username.value.trim()
  if (!name) return '同'
  // 中文取第一个字，英文取首字母大写
  const first = name.charAt(0)
  return /[a-zA-Z]/.test(first) ? first.toUpperCase() : first
})

const navItems: {
  path: string
  label: string
  icon: typeof Home
  live?: boolean
}[] = [
  { path: '/',           label: '首页',     icon: Home },
  { path: '/checkin',    label: '打卡',     icon: CheckCircle, live: true },
  { path: '/assessment', label: '自测',     icon: ClipboardList },
  { path: '/logs',       label: '训练日志',  icon: FileText }
]

function isActive(path: string) {
  if (path === '/') return route.path === '/'
  return route.path.startsWith(path)
}

async function loadCoachFeedbackUnread() {
  if (authStore.isCoach) {
    coachFeedbackUnread.value = 0
    return
  }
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
    console.warn('[UserTopNav] coach feedback unread check failed', e)
    coachFeedbackUnread.value = 0
  }
}

onMounted(() => {
  void loadCoachFeedbackUnread()
})

watch(
  () => [route.fullPath, authStore.user?.id] as const,
  () => {
    void loadCoachFeedbackUnread()
  }
)
</script>

<template>
  <nav class="brand-nav" aria-label="用户主导航">
    <div class="brand-nav-inner">
      <!-- ============ Brand logotype ============ -->
      <router-link to="/" class="brand-mark" aria-label="脚踝训练营 首页">
        <span class="brand-mark-tag" aria-hidden="true">
          <span class="brand-mark-tag-dot" aria-hidden="true" />
        </span>
        <span class="brand-mark-text">
          <span class="brand-mark-cn">
            脚踝训练营<span class="brand-mark-dot" aria-hidden="true">·</span>
          </span>
          <span class="brand-mark-en">
            ANKLE&nbsp;<span class="brand-mark-en-strong">CAMP</span>
            <span class="brand-mark-en-sep" aria-hidden="true">/</span>
            RETURN&nbsp;TO&nbsp;COURT
          </span>
        </span>
      </router-link>

      <!-- ============ Nav pills ============ -->
      <div class="brand-nav-links">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="brand-link"
          :aria-label="item.label"
          :class="{
            'brand-link-active': isActive(item.path),
            'brand-link-live': item.live
          }"
        >
          <component :is="item.icon" :size="14" class="brand-link-icon" />
          <span class="brand-link-label">{{ item.label }}</span>
          <span
            v-if="item.live"
            class="brand-link-livedot"
            aria-hidden="true"
          />
          <span
            v-if="isActive(item.path)"
            class="brand-link-underline"
            aria-hidden="true"
          />
        </router-link>
      </div>

      <router-link class="brand-ask" :to="{ name: 'chat' }">
        <MessageCircle :size="16" aria-hidden="true" />
        <span>问 AI</span>
      </router-link>

      <!-- ============ User pill ============ -->
      <router-link
        to="/profile"
        class="user-pill"
        :aria-label="coachFeedbackUnread > 0
          ? `个人中心 ${username}，${coachFeedbackUnreadLabel} 条未读教练反馈`
          : `个人中心 ${username}`"
      >
        <span class="user-pill-avatar-wrap">
          <span class="user-pill-avatar" aria-hidden="true">
            {{ userInitial }}
          </span>
        </span>
        <span class="user-pill-name">{{ username }}</span>
        <span
          v-if="coachFeedbackUnread > 0"
          class="coach-feedback-unread-badge coach-feedback-unread-badge--chip"
          :aria-label="`未读教练反馈 ${coachFeedbackUnreadLabel}`"
        >{{ coachFeedbackUnreadLabel }}</span>
      </router-link>
    </div>
  </nav>
</template>

<style scoped>
/* ============ Container ============ */
.brand-nav {
  position: sticky;
  top: 0;
  z-index: 100;
  /* 软玻璃：低饱和、低不透明、强 blur + 强 saturate；不要再硬切白 */
  background: rgba(248, 247, 242, 0.58);
  -webkit-backdrop-filter: blur(26px) saturate(200%);
          backdrop-filter: blur(26px) saturate(200%);
  /* 用 inset 1px 高光 + 极轻外阴影，去掉刚性 border */
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.55),
    inset 0 -1px 0 rgba(20, 20, 20, 0.05),
    0 10px 30px -22px rgba(20, 20, 20, 0.18);
}
/* 玻璃顶上轻轻的"雾纹"，避免大面积纯色感（极弱，肉眼几乎不察觉） */
.brand-nav::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(
      80% 200% at 0% 0%,
      rgba(193, 242, 77, 0.05),
      transparent 60%
    ),
    radial-gradient(
      60% 160% at 100% 0%,
      rgba(14, 165, 160, 0.04),
      transparent 60%
    );
  mix-blend-mode: screen;
}

.brand-nav-inner {
  position: relative;
  z-index: 1;
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 var(--spacing-24);
  height: 64px;
  display: flex;
  align-items: center;
  gap: var(--spacing-24);
}

/* ============ Brand mark ============ */
.brand-mark {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  flex-shrink: 0;
  transition: opacity 0.2s var(--ease-out-soft);
}

.brand-mark:hover { opacity: 0.86; }

.brand-mark-tag {
  position: relative;
  width: 4px;
  height: 30px;
  background: var(--color-ink-pure);
  border-radius: 2px;
  flex-shrink: 0;
}
.brand-mark-tag-dot {
  position: absolute;
  top: -3px;
  left: 50%;
  transform: translateX(-50%);
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: 0 0 10px var(--color-sport-lime);
  animation: camp-glow 2.2s ease-in-out infinite;
}

.brand-mark-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  line-height: 1;
}

.brand-mark-cn {
  font-family: var(--font-cn-display);
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.025em;
  color: var(--color-ink-pure);
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
}
.brand-mark-dot {
  color: var(--color-sport-lime);
  font-weight: 900;
  font-size: 22px;
  line-height: 0.8;
  margin-left: 2px;
  text-shadow: 0 0 12px rgba(193, 242, 77, 0.5);
}

.brand-mark-en {
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI",
    "Helvetica Neue", Arial, sans-serif;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.24em;
  text-transform: uppercase;
  color: rgba(20, 20, 20, 0.55);
  margin-top: 1px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.brand-mark-en-strong { color: var(--color-ink-pure); }
.brand-mark-en-sep {
  color: rgba(20, 20, 20, 0.25);
  font-weight: 500;
}

/* ============ Nav links ============ */
.brand-nav-links {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-width: 0;
}

.brand-link {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 999px;
  font-family: var(--font-cn-display);
  font-size: 13px;
  font-weight: 600;
  color: rgba(20, 20, 20, 0.62);
  text-decoration: none;
  background: transparent;
  transition: color 0.22s var(--ease-out-soft),
    background 0.22s var(--ease-out-soft),
    transform 0.22s var(--ease-out-soft);
  white-space: nowrap;
}

.brand-link-icon {
  opacity: 0.75;
  transition: opacity 0.22s var(--ease-out-soft),
    color 0.22s var(--ease-out-soft);
}

.brand-link:hover {
  color: var(--color-ink-pure);
  background: rgba(255, 255, 255, 0.55);
  transform: translateY(-1px);
}
.brand-link:hover .brand-link-icon { opacity: 1; }

.brand-link-active {
  background: var(--color-ink-pure);
  color: var(--color-white-cloud);
  font-weight: 700;
}
.brand-link-active .brand-link-icon { opacity: 1; }
.brand-link-active:hover {
  background: var(--color-ink-pure);
  color: var(--color-white-cloud);
  transform: translateY(-1px);
}

/* lime 下划线（active 状态，黑胶囊内侧最下方一小段 lime 横条） */
.brand-link-underline {
  position: absolute;
  bottom: 4px;
  left: 50%;
  transform: translateX(-50%);
  width: 20px;
  height: 3px;
  border-radius: 3px;
  background: var(--color-sport-lime);
  box-shadow: 0 0 10px rgba(193, 242, 77, 0.85),
    0 0 2px rgba(193, 242, 77, 1);
}

/* "训练中" lime live dot：只挂在 /checkin 上 */
.brand-link-livedot {
  position: absolute;
  top: 4px;
  right: 6px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow: 0 0 8px var(--color-sport-lime),
    0 0 2px rgba(193, 242, 77, 1);
  animation: camp-glow 2s ease-in-out infinite;
}
/* 当 /checkin active 时（黑胶囊背景），lime dot 更醒目 */
.brand-link-active.brand-link-live .brand-link-livedot {
  top: 3px;
  right: 5px;
  width: 8px;
  height: 8px;
}

/* ============ User pill ============ */
.user-pill {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 14px 4px 4px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.5);
  -webkit-backdrop-filter: blur(14px) saturate(160%);
          backdrop-filter: blur(14px) saturate(160%);
  border: 1px solid rgba(255, 255, 255, 0.55);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 4px 14px -8px rgba(20, 20, 20, 0.12);
  text-decoration: none;
  flex-shrink: 0;
  transition: background 0.22s var(--ease-out-soft),
    transform 0.22s var(--ease-out-soft),
    box-shadow 0.22s var(--ease-out-soft);
}

.user-pill:hover {
  background: rgba(255, 255, 255, 0.92);
  transform: translateY(-1px);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 10px 22px -10px rgba(20, 20, 20, 0.22);
}

.user-pill-avatar-wrap {
  position: relative;
  flex-shrink: 0;
}

.user-pill-avatar {
  position: relative;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--color-ink-pure);
  color: var(--color-white-cloud);
  font-family: var(--font-cn-display);
  font-size: 12px;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  letter-spacing: 0;
}
/* 右下角 lime "online" 小点（暗示训练营成员状态） */
.user-pill-avatar::after {
  content: '';
  position: absolute;
  bottom: -2px;
  right: -2px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--color-sport-lime);
  box-shadow:
    0 0 0 2.5px rgba(248, 247, 242, 0.98),
    0 0 8px rgba(193, 242, 77, 0.7);
  animation: camp-glow 2.4s ease-in-out infinite;
}

.user-pill-name {
  font-family: var(--font-cn-display);
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text-heading);
  max-width: 80px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  letter-spacing: 0.01em;
}

/* Stays beside the user profile as the surrounding navigation scrolls. */
.brand-ask {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 44px;
  padding: 0 12px;
  border: 1px solid rgba(20, 20, 20, .12);
  border-radius: 999px;
  color: var(--color-ink-pure);
  background: var(--camp-surface);
  font-size: .875rem;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}

.brand-ask:hover,
.brand-ask.router-link-exact-active {
  background: var(--color-sport-lime);
}

/* ============ Responsive ============ */
@media (max-width: 900px) {
  .brand-nav-inner {
    gap: var(--spacing-12);
    padding: 0 var(--spacing-16);
    height: 60px;
  }
  .brand-mark-cn { font-size: 16px; }
  .brand-mark-en { font-size: 9px; letter-spacing: 0.2em; }
  .brand-mark-tag { height: 26px; }
}

@media (max-width: 768px) {
  .brand-nav-inner { height: 56px; }
  .brand-mark-en { display: none; }

  /* nav 链接横向滚动，不再居中、不再换行 */
  .brand-nav-links {
    justify-content: flex-start;
    overflow-x: auto;
    overflow-y: hidden;
    flex-wrap: nowrap;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    mask-image: linear-gradient(
      90deg,
      transparent 0,
      #000 12px,
      #000 calc(100% - 12px),
      transparent 100%
    );
    gap: 4px;
  }
  .brand-nav-links::-webkit-scrollbar { display: none; }

  .brand-link { padding: 6px 12px; font-size: 12px; }
  .brand-link-label { display: inline; }
  .brand-link-underline { width: 10px; bottom: 4px; }

  .user-pill-name { display: none; }
  .user-pill { padding: 3px; }
  .user-pill-avatar { width: 30px; height: 30px; }
  .user-pill-avatar::after { width: 7px; height: 7px; }
}

@media (max-width: 420px) {
  .brand-nav-inner { gap: 8px; }
  .brand-ask { padding-inline: 8px; }
  .brand-mark-tag { height: 24px; }
  .brand-mark-cn { font-size: 15px; }
  .brand-link-label { display: none; }
  .brand-link {
    width: 36px;
    height: 36px;
    padding: 0;
    justify-content: center;
  }
}

@media (prefers-reduced-motion: reduce) {
  .brand-link,
  .user-pill,
  .brand-mark { transition: none; }
  .brand-link:hover,
  .brand-link-active:hover,
  .user-pill:hover { transform: none; }
  .brand-mark-tag-dot { animation: none; }
}
</style>
