<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from 'vue'

const props = withDefaults(
  defineProps<{
    value: number
    duration?: number
    delay?: number
    format?: (n: number) => string
  }>(),
  { duration: 520, delay: 0 }
)

const display = ref(0)
let rafId: number | null = null
let timeoutId: number | null = null

function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true
  )
}

function animate(from: number, to: number) {
  if (rafId !== null) {
    cancelAnimationFrame(rafId)
    rafId = null
  }
  if (prefersReducedMotion() || props.duration <= 0) {
    display.value = to
    return
  }
  const start = performance.now()
  const dur = props.duration
  function step(now: number) {
    const t = Math.min(1, (now - start) / dur)
    // ease-out-cubic
    const eased = 1 - Math.pow(1 - t, 3)
    display.value = Math.round(from + (to - from) * eased)
    if (t < 1) {
      rafId = requestAnimationFrame(step)
    } else {
      rafId = null
    }
  }
  rafId = requestAnimationFrame(step)
}

function schedule() {
  if (timeoutId !== null) {
    clearTimeout(timeoutId)
    timeoutId = null
  }
  if (props.delay > 0) {
    timeoutId = window.setTimeout(
      () => animate(display.value, props.value),
      props.delay
    )
  } else {
    animate(display.value, props.value)
  }
}

onMounted(schedule)
watch(() => props.value, () => schedule())

onUnmounted(() => {
  if (rafId !== null) cancelAnimationFrame(rafId)
  if (timeoutId !== null) clearTimeout(timeoutId)
})
</script>

<template>
  <span class="camp-tabular">{{ format ? format(display) : display }}</span>
</template>
