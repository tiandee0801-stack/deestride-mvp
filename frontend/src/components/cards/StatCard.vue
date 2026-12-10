<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    value: number | string
    iconType?: 'ticket' | 'warning' | 'check' | 'users' | 'default'
    variant?: 'default' | 'danger' | 'success' | 'info'
    clickable?: boolean
  }>(),
  { iconType: 'default', variant: 'default' }
)

const emit = defineEmits<{
  (e: 'click'): void
}>()
</script>

<template>
  <div
    class="sc-card"
    :class="[`sc-${variant}`, { 'sc-clickable': clickable }]"
    @click="clickable && emit('click')"
  >
    <span class="sc-glow" aria-hidden="true" />

    <div class="sc-icon-wrap" :class="`sc-icon-${iconType}`" aria-hidden="true">
      <!-- ticket / document -->
      <svg
        v-if="iconType === 'ticket'"
        class="sc-icon-svg"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <path
          d="M9 5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v0a2 2 0 0 1-2 2h-2a2 2 0 0 1-2-2z"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <path
          d="M9 12h6M9 16h4"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
        />
      </svg>
      <!-- alert circle -->
      <svg
        v-else-if="iconType === 'warning'"
        class="sc-icon-svg"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" />
        <path
          d="M12 8v4M12 16h.01"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
        />
      </svg>
      <!-- check circle -->
      <svg
        v-else-if="iconType === 'check'"
        class="sc-icon-svg"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" />
        <path
          d="m9 12 2 2 4-4"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <!-- users -->
      <svg
        v-else-if="iconType === 'users'"
        class="sc-icon-svg"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <circle cx="9" cy="7" r="4" stroke="currentColor" stroke-width="2" />
        <path
          d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <!-- default -->
      <svg
        v-else
        class="sc-icon-svg"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="2" />
      </svg>
    </div>

    <div class="sc-body">
      <span class="sc-value">{{ value }}</span>
      <span class="sc-title">{{ title }}</span>
    </div>

    <span v-if="clickable" class="sc-arrow-wrap" aria-hidden="true">
      <svg
        class="sc-arrow"
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M5 12h14M13 6l6 6-6 6"
          stroke="currentColor"
          stroke-width="2.8"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </span>
  </div>
</template>

<style scoped>
.sc-card {
  position: relative;
  display: flex;
  align-items: stretch;
  gap: 20px;
  min-height: 180px;
  padding: 32px 30px;
  background: rgba(15, 23, 42, 0.62);
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 28px;
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
  box-shadow: 0 8px 32px -8px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.06);
  overflow: visible;
  font-family: inherit;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.sc-clickable {
  cursor: pointer;
}

.sc-clickable:hover {
  transform: translateY(-3px);
  box-shadow: 0 16px 40px -12px rgba(0, 0, 0, 0.56);
}

.sc-glow {
  position: absolute;
  top: -24px;
  right: -24px;
  width: 96px;
  height: 96px;
  border-radius: 50%;
  pointer-events: none;
  opacity: 0.55;
}

.sc-default .sc-glow {
  background: radial-gradient(circle, rgba(99, 102, 241, 0.4), transparent 70%);
}
.sc-default .sc-value {
  color: #c7d2fe;
}
.sc-default:hover {
  border-color: rgba(99, 102, 241, 0.35);
}

.sc-danger .sc-glow {
  background: radial-gradient(circle, rgba(251, 113, 133, 0.4), transparent 70%);
}
.sc-danger .sc-value {
  color: #fda4af;
}
.sc-danger {
  border-color: rgba(251, 113, 133, 0.18);
}
.sc-danger:hover {
  border-color: rgba(251, 113, 133, 0.38);
}

.sc-success .sc-glow {
  background: radial-gradient(circle, rgba(52, 211, 153, 0.38), transparent 70%);
}
.sc-success .sc-value {
  color: #6ee7b7;
}
.sc-success {
  border-color: rgba(52, 211, 153, 0.18);
}
.sc-success:hover {
  border-color: rgba(52, 211, 153, 0.36);
}

.sc-info .sc-glow {
  background: radial-gradient(circle, rgba(56, 189, 248, 0.38), transparent 70%);
}
.sc-info .sc-value {
  color: #7dd3fc;
}
.sc-info {
  border-color: rgba(56, 189, 248, 0.18);
}
.sc-info:hover {
  border-color: rgba(56, 189, 248, 0.36);
}

.sc-icon-wrap {
  width: 56px;
  height: 56px;
  flex-shrink: 0;
  border-radius: 16px;
  background: rgba(148, 163, 184, 0.1);
  border: 1px solid rgba(148, 163, 184, 0.14);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1;
  align-self: center;
  color: #e2e8f0;
}

.sc-icon-svg {
  width: 24px;
  height: 24px;
  display: block;
}

.sc-icon-warning {
  color: #fda4af;
}
.sc-icon-check {
  color: #6ee7b7;
}
.sc-icon-users {
  color: #7dd3fc;
}
.sc-icon-ticket {
  color: #c7d2fe;
}

.sc-body {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 10px;
  z-index: 1;
  flex: 1;
  min-width: 0;
  padding-right: 4px;
  overflow: visible;
}

.sc-value {
  font-size: 48px;
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.03em;
}

.sc-title {
  font-size: 16px;
  color: #94a3b8;
  font-weight: 500;
  line-height: 1.35;
  white-space: normal;
  word-break: keep-all;
}

.sc-card .sc-arrow-wrap {
  align-self: center;
  margin-left: auto;
  flex-shrink: 0;
  z-index: 2;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: none;
  border: none;
  box-shadow: none;
  border-radius: 0;
  padding: 0;
  transition: transform 0.18s ease;
}

.sc-card .sc-arrow {
  width: 22px;
  height: 22px;
  display: block;
  color: #7dd3fc;
  opacity: 1;
  flex-shrink: 0;
  transition: color 0.18s ease;
}

.sc-card.sc-clickable:hover .sc-arrow-wrap {
  transform: translateX(2px);
}

.sc-card.sc-clickable:hover .sc-arrow {
  color: #a5f3fc;
}
</style>
