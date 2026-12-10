<script setup lang="ts">
import { computed, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  ClipboardList,
  FileText,
  ListChecks
} from 'lucide-vue-next'
import { campNames, campPreviews } from '@/components/camps/campPreview'
import { isNativePreview } from '@/native/runtime'

const route = useRoute()
const fromCamps = computed(() => route.query.from === 'camps')
const selectedCamp = computed(() => campPreviews.find(camp => camp.id === route.query.camp)?.id)
const feedbackSlots = [
  { label: '训练前', prompt: '开始前的感受和限制' },
  { label: '训练中', prompt: '执行过程和中止原因' },
  { label: '训练后', prompt: '身体反应和后续变化' },
  { label: '次日', prompt: '次日恢复及活动感受' }
]

watch(selectedCamp, async (camp) => {
  if (!camp) return
  await nextTick()
  document.getElementById(`camp-preview-${camp}`)?.scrollIntoView({ block: 'start' })
}, { immediate: true })
</script>

<template>
  <main class="camp-preview">
    <div class="camp-preview-inner">
      <header class="camp-preview-nav">
        <span class="camp-preview-brand">DeeStride</span>
        <span v-if="isNativePreview">App 本机预览</span>
        <router-link v-else-if="fromCamps" :to="{ name: 'camps' }">
          <ArrowLeft :size="16" aria-hidden="true" />
          返回我的训练营
        </router-link>
        <router-link v-else :to="{ name: 'login', query: { next: 'camps' } }">
          登录进入我的训练营
          <ArrowRight :size="16" aria-hidden="true" />
        </router-link>
      </header>

      <section class="camp-preview-hero" aria-labelledby="camp-preview-title">
        <p class="camp-preview-label">功能预览</p>
        <h1 id="camp-preview-title">脚踝运动复训训练营</h1>
        <p>三个训练营都可以直接浏览。这里展示课程大纲和训练界面示例，实际训练安排以筛查结果及各营开通状态为准。</p>
        <p v-if="isNativePreview" class="camp-preview-native-caption">学员登录和训练记录功能待真机联调。</p>
      </section>

      <div class="camp-preview-list">
        <details
          v-for="camp in campPreviews"
          :id="`camp-preview-${camp.id}`"
          :key="camp.id"
          :open="selectedCamp === camp.id"
          class="camp-preview-details"
        >
          <summary>
            <span class="camp-preview-summary">
              <span class="camp-preview-name">{{ campNames[camp.id] }}</span>
              <span>{{ camp.intro }}</span>
              <span class="camp-preview-action camp-preview-open">查看课程与训练示例</span>
              <span class="camp-preview-action camp-preview-close">收起课程与训练示例</span>
            </span>
          </summary>
          <div class="camp-preview-content">
            <dl class="camp-preview-entry camp-preview-fields">
              <dt>适用学员</dt>
              <dd>{{ camp.audience }}</dd>
              <dt>参加方式</dt>
              <dd>{{ camp.enrollment }}</dd>
            </dl>
            <div class="camp-preview-grid">
              <section class="camp-preview-tile">
                <h2><BookOpen :size="20" aria-hidden="true" /> 课程大纲</h2>
                <ol class="camp-preview-lessons">
                  <li v-for="lesson in camp.lessons" :key="lesson">{{ lesson }}</li>
                </ol>
                <div v-if="camp.learningTools" class="camp-preview-tool-list">
                  <h3>{{ camp.learningTools.label }}</h3>
                  <ul>
                    <li v-for="tool in camp.learningTools.items" :key="tool">{{ tool }}</li>
                  </ul>
                </div>
              </section>
              <section class="camp-preview-tile">
                <h2><ClipboardList :size="20" aria-hidden="true" /> 训练卡</h2>
                <p class="camp-preview-task">{{ camp.task }}</p>
                <p>{{ camp.taskContext }}</p>
                <span class="camp-preview-status">待教练安排</span>
              </section>
              <section class="camp-preview-tile">
                <h2><ListChecks :size="20" aria-hidden="true" /> 四时点训练反馈</h2>
                <p>{{ camp.feedbackFocus }}</p>
                <dl class="camp-preview-fields">
                  <template v-for="slot in feedbackSlots" :key="slot.label">
                    <dt>{{ slot.label }}</dt>
                    <dd>{{ slot.prompt }}</dd>
                  </template>
                </dl>
              </section>
              <section class="camp-preview-tile">
                <h2><FileText :size="20" aria-hidden="true" /> 教练复核与阶段报告</h2>
                <p>{{ camp.review }}</p>
                <dl class="camp-preview-fields camp-preview-report">
                  <dt>当前状态</dt>
                  <dd>待教练复核</dd>
                  <dt>报告内容</dt>
                  <dd>{{ camp.report }}</dd>
                </dl>
              </section>
            </div>
          </div>
        </details>
      </div>
    </div>
  </main>
</template>

<style scoped>
.camp-preview {
  min-height: 100vh;
  padding: 0 clamp(16px, 4vw, 48px) clamp(32px, 6vw, 64px);
  background: var(--camp-page-bg);
  color: var(--color-ink-pure);
}

.camp-preview-inner {
  max-width: 950px;
  margin: 0 auto;
}

.camp-preview-nav {
  position: sticky;
  top: 0;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 16px 0;
  background: var(--camp-page-bg);
}

.camp-preview-brand {
  font-family: var(--font-cn-display);
  font-size: 1.125rem;
  font-weight: 800;
}

.camp-preview-nav a {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: inherit;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 4px;
}

.camp-preview-hero {
  margin-bottom: 18px;
  padding: clamp(20px, 5vw, 46px);
  border-radius: var(--radius-cards);
  background: var(--color-ink-pure);
}

.camp-preview-hero h1,
.camp-preview-hero p {
  margin: 0;
  color: #fff;
}

.camp-preview-native-caption { padding-top: 8px; font-size: .875rem; }

.camp-preview-hero h1 {
  margin-block: 8px 12px;
  font-size: clamp(1.65rem, 5vw, 3rem);
  line-height: 1.2;
}

.camp-preview-hero .camp-preview-label {
  color: var(--color-sport-lime);
  font-size: .875rem;
  font-weight: 700;
}

.camp-preview-list {
  display: grid;
  gap: 12px;
}

.camp-preview-details {
  scroll-margin-top: 80px;
  border: 1px solid rgba(10, 10, 10, .12);
  border-radius: var(--radius-cards);
  background: var(--camp-surface);
}

.camp-preview-details summary {
  padding: 18px clamp(16px, 4vw, 28px);
  cursor: pointer;
}

.camp-preview-summary {
  display: inline-grid;
  gap: 6px;
  width: calc(100% - 24px);
  vertical-align: top;
}

.camp-preview-name {
  font-size: 1.125rem;
  font-weight: 800;
}

.camp-preview-action {
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.camp-preview-close,
.camp-preview-details[open] .camp-preview-open {
  display: none;
}

.camp-preview-details[open] .camp-preview-close {
  display: inline;
}

.camp-preview-content {
  padding: 0 clamp(16px, 4vw, 28px) 24px;
}

.camp-preview-entry {
  margin-bottom: 14px;
  padding: 10px 12px;
  border-left: 3px solid var(--color-sport-lime);
  background: var(--camp-surface-soft);
}

.camp-preview-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.camp-preview-tile {
  display: grid;
  align-content: start;
  gap: 10px;
  padding: 14px;
  border: 1px solid rgba(10, 10, 10, .12);
  border-radius: 12px;
}

.camp-preview-tile h2 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 1rem;
}

.camp-preview-tile p,
.camp-preview-lessons,
.camp-preview-tool-list h3,
.camp-preview-tool-list ul,
.camp-preview-tile .camp-preview-fields {
  margin: 0;
}

.camp-preview-tool-list {
  padding: 10px;
  border-radius: 6px;
  background: var(--camp-surface-soft);
}

.camp-preview-tool-list h3 {
  font-size: .875rem;
}

.camp-preview-tool-list ul {
  margin-top: 5px;
  padding-inline-start: 18px;
  list-style: disc;
}

.camp-preview-lessons {
  list-style: decimal;
  padding-inline-start: 22px;
}

.camp-preview-task {
  font-weight: 700;
}

.camp-preview-fields {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 6px 12px;
}

.camp-preview-fields dt {
  font-weight: 700;
}

.camp-preview-fields dd {
  margin: 0;
}

.camp-preview-report {
  padding: 10px;
  border-radius: 6px;
  background: var(--camp-surface-soft);
}

.camp-preview-status {
  justify-self: start;
  padding: 4px 8px;
  border-radius: 6px;
  background: var(--camp-surface-soft);
  font-size: .875rem;
}

@media (max-width: 680px) {
  .camp-preview-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
