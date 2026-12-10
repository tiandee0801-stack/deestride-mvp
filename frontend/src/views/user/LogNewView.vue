<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import DatePicker from '@/components/form/DatePicker.vue'
import ChipRadioGroup from '@/components/form/ChipRadioGroup.vue'
import PainSlider from '@/components/form/PainSlider.vue'
import SwitchInput from '@/components/form/SwitchInput.vue'
import RiskAlert from '@/components/common/RiskAlert.vue'
import { createTrainingLog } from '@/api/trainingLogs'
import { useAuthStore } from '@/stores/auth'
import { requireUserId } from '@/utils/authUser'
import type { TrainingLog } from '@/api/types'

const router = useRouter()
const authStore = useAuthStore()
const { user } = storeToRefs(authStore)

const loading = ref(false)

// Form data
const logDate = ref(new Date().toISOString().split('T')[0])
const stage = ref('recover')
const content = ref('')
const completionStatus = ref('completed')
const painScore = ref(3)
const swellingChange = ref<TrainingLog['swellingChange']>('none')
const instabilityStatus = ref<TrainingLog['instabilityStatus']>('none')
const fatigueLever = ref('3')
const note = ref('')
const needCoachReview = ref(false)

const stageOptions = [
  { value: 'protect', label: '保护期' },
  { value: 'recover', label: '恢复期' },
  { value: 'strengthen', label: '强化期' },
  { value: 'return', label: '重返期' }
]

const completionOptions = [
  { value: 'completed', label: '全部完成' },
  { value: 'partial', label: '部分完成' },
  { value: 'incomplete', label: '未完成' }
]

const swellingOptions = [
  { value: 'none', label: '无' },
  { value: 'reduced', label: '减轻' },
  { value: 'increased', label: '加重' }
]

const instabilityOptions = [
  { value: 'none', label: '无' },
  { value: 'slight', label: '轻微' },
  { value: 'obvious', label: '明显' }
]

const fatigueOptions = [
  { value: '1', label: '1' },
  { value: '2', label: '2' },
  { value: '3', label: '3' },
  { value: '4', label: '4' },
  { value: '5', label: '5' }
]

const riskLevel = computed(() => {
  if (swellingChange.value === 'increased' || painScore.value >= 8) return 'high'
  if (painScore.value >= 7 || instabilityStatus.value === 'obvious') return 'medium'
  return 'low'
})

const riskMessage = computed(() => {
  if (swellingChange.value === 'increased' || painScore.value >= 8) {
    return '提交后将自动通知教练'
  }
  if (painScore.value >= 7 || instabilityStatus.value === 'obvious') {
    return '建议及时告知教练'
  }
  return ''
})

async function handleSubmit() {
  if (!content.value.trim()) {
    alert('请填写训练内容')
    return
  }

  loading.value = true
  try {
    const stageLabel =
      stageOptions.find((o) => o.value === stage.value)?.label ?? '训练'
    const title = `训练日志 · ${stageLabel} · ${logDate.value}`
    let bodyContent = content.value.trim()
    const noteTrim = note.value.trim()
    if (noteTrim) {
      bodyContent += `\n\n备注：${noteTrim}`
    }

    await createTrainingLog({
      user_id: requireUserId(user.value, '请先登录后再记录训练'),
      title,
      content: bodyContent,
      media_url: '',
      pain_before: painScore.value,
      pain_after: painScore.value,
      swelling_change: swellingChange.value,
      instability_status: instabilityStatus.value,
      completion_status: completionStatus.value as TrainingLog['completionStatus'],
      stage: stage.value as TrainingLog['stage']
    })
    router.push({ path: '/logs', query: { refresh: String(Date.now()) } })
  } catch (e) {
    console.error('[LogNewView] createTrainingLog failed', e)
    alert('提交失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function goBack() {
  router.push('/logs')
}
</script>

<template>
  <div class="log-new-page">
    <main class="page-content">
      <button class="back-btn" @click="goBack">← 返回列表</button>

      <h1 class="page-title">新建训练日志</h1>

      <form class="log-form" @submit.prevent="handleSubmit">
        <div class="form-group">
          <label class="form-label">训练日期</label>
          <DatePicker v-model="logDate" />
        </div>

        <div class="form-group">
          <label class="form-label">训练阶段</label>
          <ChipRadioGroup v-model="stage" :options="stageOptions" />
        </div>

        <div class="form-group">
          <label class="form-label">训练内容 *</label>
          <textarea
            v-model="content"
            class="form-textarea"
            placeholder="描述今天的训练内容..."
            rows="4"
          ></textarea>
        </div>

        <div class="form-group">
          <label class="form-label">完成情况</label>
          <ChipRadioGroup v-model="completionStatus" :options="completionOptions" />
        </div>

        <div class="form-group">
          <label class="form-label">疼痛评分</label>
          <PainSlider v-model="painScore" :show-labels="true" />
        </div>

        <div class="form-group">
          <label class="form-label">肿胀变化</label>
          <ChipRadioGroup v-model="swellingChange" :options="swellingOptions" />
        </div>

        <div class="form-group">
          <label class="form-label">不稳感</label>
          <ChipRadioGroup v-model="instabilityStatus" :options="instabilityOptions" />
        </div>

        <div class="form-group">
          <label class="form-label">疲劳程度</label>
          <ChipRadioGroup v-model="fatigueLever" :options="fatigueOptions" />
        </div>

        <div class="form-group">
          <label class="form-label">训练备注</label>
          <textarea
            v-model="note"
            class="form-textarea"
            placeholder="其他备注信息（选填）"
          ></textarea>
        </div>

        <div class="form-group">
          <SwitchInput
            v-model="needCoachReview"
            label="需要教练查看"
          />
        </div>

        <RiskAlert
          v-if="riskMessage"
          :level="riskLevel"
          :message="riskMessage"
          class="mb-lg"
        />

        <button
          type="submit"
          class="btn btn-primary btn-full"
          :disabled="loading"
        >
          {{ loading ? '提交中...' : '提交日志' }}
        </button>
      </form>
    </main>
  </div>
</template>

<style scoped>
.log-new-page {
  width: 100%;
}

.page-content {
  max-width: 800px;
  margin: 0 auto;
  padding: var(--spacing-32) var(--spacing-24);
}

.back-btn {
  display: inline-flex;
  align-items: center;
  padding: 8px 0;
  margin: 8px 0;
  font-size: 14px;
  color: var(--color-primary);
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 24px;
}

.log-form {
  background-color: var(--color-bg-card);
  padding: 24px 16px;
  border-radius: 12px;
  box-shadow: var(--shadow-sm);
}
</style>
