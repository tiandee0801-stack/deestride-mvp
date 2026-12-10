<script setup lang="ts">
import { computed } from 'vue'

type Stage = 'protect' | 'recover' | 'strengthen' | 'return'

const props = defineProps<{
  current: Stage
}>()

const stages: { key: Stage; label: string; labelEn: string }[] = [
  { key: 'protect',    label: '保护期', labelEn: 'Protect' },
  { key: 'recover',    label: '恢复期', labelEn: 'Recover' },
  { key: 'strengthen', label: '强化期', labelEn: 'Strengthen' },
  { key: 'return',     label: '重返期', labelEn: 'Return' }
]

const currentIdx = computed(() =>
  stages.findIndex(s => s.key === props.current)
)
</script>

<template>
  <ol class="stage-timeline" aria-label="康复阶段进度">
    <li
      v-for="(s, idx) in stages"
      :key="s.key"
      class="stage-step"
      :class="{
        'is-done': idx < currentIdx,
        'is-current': idx === currentIdx,
        'is-future': idx > currentIdx
      }"
    >
      <span
        v-if="idx < stages.length - 1"
        class="stage-connector"
        :class="{ 'connector-done': idx < currentIdx }"
        aria-hidden="true"
      />
      <span class="stage-dot" :class="`dot-${s.key}`" aria-hidden="true">
        <span class="stage-dot-inner" />
      </span>
      <span class="stage-label">
        <span class="stage-label-en">{{ s.labelEn }}</span>
        <span class="stage-label-cn">{{ s.label }}</span>
      </span>
    </li>
  </ol>
</template>

<style scoped>
.stage-timeline {
  list-style: none;
  margin: 0;
  padding: var(--spacing-12) 0;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  position: relative;
}

.stage-step {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-10);
  text-align: center;
  z-index: 1;
}

/* Dot */
.stage-dot {
  position: relative;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--color-bg-card);
  border: 2px solid var(--color-border-subtle);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: width 0.28s var(--ease-out-soft),
    height 0.28s var(--ease-out-soft),
    background 0.28s var(--ease-out-soft),
    border-color 0.28s var(--ease-out-soft);
  z-index: 1;
}

.stage-dot-inner {
  width: 0;
  height: 0;
  border-radius: 50%;
  background: transparent;
  transition: all 0.28s var(--ease-out-soft);
}

.is-done .stage-dot {
  background: var(--color-deep-plum);
  border-color: var(--color-deep-plum);
}
.is-done .stage-dot-inner {
  width: 4px;
  height: 4px;
  background: var(--color-amber-pop);
}

.is-current .stage-dot {
  width: 18px;
  height: 18px;
  background: var(--color-white-cloud);
  border-width: 3px;
}
.is-current .dot-protect    { border-color: var(--color-stage-protect); }
.is-current .dot-recover    { border-color: var(--color-stage-recover); }
.is-current .dot-strengthen { border-color: var(--color-stage-strengthen); }
.is-current .dot-return     { border-color: var(--color-stage-return); }

.is-current .stage-dot-inner {
  width: 6px;
  height: 6px;
  background: var(--color-amber-pop);
  animation: camp-pulse-ring 2.4s var(--ease-out-soft) infinite;
}

.is-future .stage-dot {
  background: var(--color-bg-page);
  border-color: var(--color-border-subtle);
}

/* Connector */
.stage-connector {
  position: absolute;
  top: 19px; /* aligns with dot center after gap */
  left: 50%;
  width: 100%;
  height: 2px;
  background: var(--color-border-subtle);
  z-index: 0;
}

.connector-done {
  background: var(--color-deep-plum);
}

/* Label */
.stage-label {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.stage-label-en {
  font-family: var(--font-rules-font);
  font-size: 14px;
  letter-spacing: 0.04em;
  color: var(--color-text-muted);
  text-transform: uppercase;
}

.stage-label-cn {
  font-family: var(--font-cn-display);
  font-size: 13px;
  color: var(--color-text-secondary);
}

.is-current .stage-label-en {
  color: var(--color-text-heading);
  font-weight: var(--font-weight-medium);
}

.is-current .stage-label-cn {
  color: var(--color-text-primary);
  font-weight: var(--font-weight-medium);
}

@media (max-width: 640px) {
  .stage-label-en { font-size: 12px; }
  .stage-label-cn { font-size: 11px; }
  .stage-connector { top: 17px; }
}

@media (prefers-reduced-motion: reduce) {
  .stage-dot,
  .stage-dot-inner { transition: none; }
  .is-current .stage-dot-inner { animation: none; }
}
</style>
