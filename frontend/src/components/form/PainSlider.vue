<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  modelValue: number
  min?: number
  max?: number
  showLabels?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: number): void
}>()

const min = props.min ?? 0
const max = props.max ?? 10

const sliderClass = computed(() => {
  if (props.modelValue >= 8) return 'slider-high'
  if (props.modelValue === 7) return 'slider-medium'
  return 'slider-low'
})

const riskMessage = computed(() => {
  if (props.modelValue >= 8) return '疼痛评分较高，提交后将通知教练'
  if (props.modelValue === 7) return '疼痛较明显，注意休息'
  return ''
})

const fillPercentage = computed(() => {
  return ((props.modelValue - min) / (max - min)) * 100
})

function handleInput(event: Event) {
  const target = event.target as HTMLInputElement
  emit('update:modelValue', parseInt(target.value))
}
</script>

<template>
  <div class="pain-slider" :class="sliderClass">
    <div class="slider-header">
      <span class="slider-value">{{ modelValue }}</span>
    </div>

    <div class="slider-container">
      <input
        type="range"
        :min="min"
        :max="max"
        :value="modelValue"
        @input="handleInput"
        class="slider-input"
        :style="{ '--fill-percentage': fillPercentage + '%' }"
      />
      <div v-if="showLabels" class="slider-labels">
        <span>{{ min }} 无痛</span>
        <span>{{ max }} 剧痛</span>
      </div>
    </div>

    <div v-if="riskMessage" class="slider-risk-message" :class="sliderClass">
      {{ riskMessage }}
    </div>
  </div>
</template>

<style scoped>
.pain-slider {
  padding: 8px 0;
}

.slider-header {
  display: flex;
  justify-content: center;
  margin-bottom: 8px;
}

.slider-value {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 32px;
  font-size: 16px;
  font-weight: 700;
  border-radius: 8px;
}

.slider-low .slider-value {
  background-color: #E6F7F6;
  color: #0EA5A0;
}

.slider-medium .slider-value {
  background-color: #FEF3C7;
  color: #D97706;
}

.slider-high .slider-value {
  background-color: #FEE2E2;
  color: #DC2626;
}

.slider-container {
  position: relative;
}

.slider-input {
  width: 100%;
  height: 8px;
  -webkit-appearance: none;
  appearance: none;
  border-radius: 4px;
  outline: none;
  background: linear-gradient(to right,
    #0EA5A0 0%,
    #0EA5A0 60%,
    #D97706 70%,
    #DC2626 100%
  );
}

.slider-input::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #FFFFFF;
  cursor: pointer;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
  border: 2px solid currentColor;
}

.slider-low .slider-input::-webkit-slider-thumb {
  border-color: #0EA5A0;
}

.slider-medium .slider-input::-webkit-slider-thumb {
  border-color: #D97706;
}

.slider-high .slider-input::-webkit-slider-thumb {
  border-color: #DC2626;
}

.slider-input::-moz-range-thumb {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #FFFFFF;
  cursor: pointer;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
  border: 2px solid #0EA5A0;
}

.slider-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.slider-risk-message {
  margin-top: 12px;
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 13px;
  text-align: center;
}

.slider-risk-message.slider-medium {
  background-color: #FEF3C7;
  color: #D97706;
}

.slider-risk-message.slider-high {
  background-color: #FEE2E2;
  color: #DC2626;
}
</style>
