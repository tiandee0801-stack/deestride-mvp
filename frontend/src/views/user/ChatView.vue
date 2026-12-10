<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import RiskAlert from '@/components/common/RiskAlert.vue'
import CoachReviewRequest from '@/components/ask/CoachReviewRequest.vue'
import LoadingSkeleton from '@/components/common/LoadingSkeleton.vue'
import { askQuestion, getAskHistory, getAskTrainingContext, type AskTrainingContext } from '@/api/ask'
import type { AskHistoryItem, AskReference, AskResponse, AskSource } from '@/api/types'
import type { RiskTicketStatus, RiskTicketSubmission } from '@/api/riskTickets'
import { useAuthStore } from '@/stores/auth'
import { getOptionalUserId } from '@/utils/authUser'
import { MessageCircle, Send } from 'lucide-vue-next'

type ChatMessage = {
  id: number
  role: 'user' | 'assistant'
  content: string
  createdAt: string
  finalAnswerType?: string
  retrievalMethod?: string
  riskLevel?: 'high' | 'medium' | 'low'
  ticketId?: number | null
  ticketStatus?: RiskTicketStatus | null
  ticketSubmission?: RiskTicketSubmission | null
  sources?: AskSource[]
  guidanceReferences?: AskReference[]
  logId?: number | null
  question?: string
  trainingTaskId?: number
  trainingTitle?: string
  isError?: boolean
}

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const trainingContext = ref<AskTrainingContext>()
const contextSelected = ref(false)
const contextLoading = ref(false)
const contextError = ref('')
const historyError = ref(false)
const contextQuery = computed(() => route.query.training_task_id)
let disposed = false

const loading = ref(true)
const sending = ref(false)
const syncNotice = ref('')
const messages = ref<ChatMessage[]>([])
const inputText = ref('')
const messagesContainer = ref<HTMLElement | null>(null)
const chatBottomRef = ref<HTMLElement | null>(null)
let nextMessageId = 1

watch(contextQuery, async (raw, _previous, onCleanup) => {
  trainingContext.value = undefined
  contextSelected.value = false
  contextLoading.value = false
  contextError.value = ''
  if (raw === undefined) return
  const id = typeof raw === 'string' && /^[1-9]\d*$/.test(raw) ? Number(raw) : NaN
  if (!Number.isSafeInteger(id)) {
    contextError.value = '训练入口信息无效，仍可发送普通问题。'
    return
  }

  const controller = new AbortController()
  onCleanup(() => controller.abort())
  contextLoading.value = true
  try {
    const context = await getAskTrainingContext(id, controller.signal)
    if (controller.signal.aborted) return
    if (context.id !== id || !context.title?.trim()) {
      contextError.value = '没能确认这张训练卡，仍可发送普通问题。'
      return
    }
    trainingContext.value = context
  } catch {
    if (!controller.signal.aborted) {
      contextError.value = '这张训练卡当前无法关联，仍可发送普通问题。'
    }
  } finally {
    if (!controller.signal.aborted) contextLoading.value = false
  }
}, { immediate: true })

function removeTrainingContext() {
  contextSelected.value = false
  const query = { ...route.query }
  delete query.training_task_id
  void router.replace({ name: 'chat', query })
}

onBeforeRouteLeave(() => {
  if (!authStore.user) return true
  if (sending.value) return window.confirm('问题正在提交。离开后可以在问答历史核对结果，是否继续？')
  return !inputText.value.trim() || window.confirm('当前有未发送的问题。离开后需要重新填写，是否继续？')
})

onUnmounted(() => { disposed = true })

/** 常见问题推荐位：后续可替换为教练端配置或后端返回 */
const SUGGESTED_QUESTIONS = [
  '如果训练时疼痛加重，需要留意什么？',
  '训练后肿胀正常吗？',
  '勾脚受限应该注意什么？',
  '什么时候可以恢复跑跳？'
] as const

const disclaimer = '以上建议仅供参考，不构成医学诊断。如有疼痛加重或其他异常，请及时就医。'

const DISCLAIMER_PATTERNS = [
  /以上建议仅供参考[，,]\s*不构成医学(?:诊断|判断)[。.]?/g,
  /以上内容仅供参考[，,]\s*不构成医学(?:诊断|判断)[。.]?/g,
  /以上(?:建议|内容)仅供参考[，,]\s*不构成医学(?:诊断|判断)[。.]?/g
]

const RAG_OPENING_PATTERNS = [
  /^根据训练营知识库[，,]\s*和(?:你|您)问题最相关的内容如下[：:]\s*/u,
  /^根据训练营知识库[，,]\s*与(?:你|您)问题最相关的内容如下[：:]\s*/u,
  /^根据训练营知识库[，,]\s*相关内容如下[：:]\s*/u,
  /^根据资料[，,]\s*相关内容如下[：:]\s*/u,
  /^以下是和(?:你|您)问题最相关的内容[：:]\s*/u
]

const RAG_META_LINE_PATTERNS = [
  /^>\s*用途[：:].*$/gmu,
  /^>\s*注意：本文档内容仅用于系统测试.*$/gmu,
  /^用途[：:].*测试.*$/gmu,
  /^本文档内容仅用于系统测试.*$/gmu,
  /^RAG 命中与下架效果.*$/gmu,
  /^恢复前删除后不应被 RAG 命中.*$/gmu,
  /^恢复后应重新被 RAG 命中.*$/gmu
]

const RAG_DEBUG_HEADING_PATTERNS = [
  /^#\d+\s+.*$/gmu,
  /^#{1,6}\s+/gmu
]

function stripMarkdownSymbols(text: string): string {
  return text
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*\*/g, '')
    .replace(/__([^_]+)__/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/^[-*_]{3,}\s*$/gm, '')
}

function sanitizeAnswerForDisplay(answer: string): string {
  let text = stripMarkdownSymbols(answer || '')
  for (const pattern of RAG_OPENING_PATTERNS) {
    text = text.replace(pattern, '')
  }
  for (const pattern of RAG_META_LINE_PATTERNS) {
    text = text.replace(pattern, '')
  }
  for (const pattern of RAG_DEBUG_HEADING_PATTERNS) {
    text = text.replace(pattern, '')
  }
  for (const pattern of DISCLAIMER_PATTERNS) {
    text = text.replace(pattern, '')
  }
  return text
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .replace(/[ \t]+$/gm, '')
    .trim()
}

function getDisplayContent(msg: ChatMessage): string {
  if (msg.role !== 'assistant' || msg.isError) {
    return msg.content
  }
  return sanitizeAnswerForDisplay(msg.content)
}

onMounted(async () => {
  loading.value = true
  try {
    const userId = getOptionalUserId(authStore.user)
    if (userId) {
      const history = await getAskHistory({ user_id: userId, limit: 20 })
      messages.value = mapHistoryToMessages(history)
    }
  } catch {
    historyError.value = true
  } finally {
    loading.value = false
    scheduleScrollToLatest(false)
  }
})

function scrollToLatest({ smooth = true }: { smooth?: boolean } = {}) {
  const target = chatBottomRef.value
  if (target) {
    target.scrollIntoView({
      behavior: smooth ? 'smooth' : 'auto',
      block: 'end'
    })
    return
  }
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

async function scheduleScrollToLatest(smooth = true) {
  await nextTick()
  scrollToLatest({ smooth })
  window.setTimeout(() => scrollToLatest({ smooth }), 80)
  window.setTimeout(() => scrollToLatest({ smooth: false }), 250)
}

watch(sending, (isSending) => {
  if (isSending) {
    void scheduleScrollToLatest()
  }
})

watch(syncNotice, (notice) => {
  if (notice) {
    void scheduleScrollToLatest()
  }
})

function mapHistoryToMessages(history: AskHistoryItem[]): ChatMessage[] {
  const ordered = [...history].reverse()
  const result: ChatMessage[] = []
  for (const item of ordered) {
    result.push({
      id: nextMessageId++,
      role: 'user',
      content: item.query,
      createdAt: item.created_at
    })
    result.push(buildAssistantMessage(historyItemToAskResponse(item), item.query, item.created_at))
  }
  return result
}

function isoNow(): string {
  return new Date().toISOString()
}

function mapRiskLevel(level?: string | null): ChatMessage['riskLevel'] | undefined {
  if (!level) return undefined
  const v = level.toLowerCase()
  if (v === 'high' || v === 'emergency') return 'high'
  if (v === 'medium') return 'medium'
  if (v === 'low') return 'low'
  return undefined
}

function isRiskMessage(msg: ChatMessage): boolean {
  return (
    msg.finalAnswerType === 'risk_warning' ||
    msg.riskLevel === 'high'
  )
}

function riskCoachNotice(msg: ChatMessage): string {
  const descriptions: Record<RiskTicketStatus, string> = {
    open: '工单已建立，等待教练处理。',
    processing: '工单正在处理。',
    replied: '教练已回复，可查看工单。',
    closed: '工单已关闭，可查看历史记录。'
  }
  if (msg.ticketStatus) return descriptions[msg.ticketStatus]
  if (msg.ticketSubmission === 'failed') return '工单提交失败，请通过现有服务渠道联系教练。'
  if (msg.ticketSubmission === 'not_recorded') return '未查到与这条提醒关联的工单。'
  return '此次提醒未建立工单。'
}

function buildAssistantMessage(
  response: AskResponse,
  question: string,
  createdAt?: string,
  training?: AskTrainingContext
): ChatMessage {
  return {
    id: nextMessageId++,
    role: 'assistant',
    content: sanitizeAnswerForDisplay(response.answer),
    createdAt: createdAt || isoNow(),
    finalAnswerType: response.final_answer_type,
    retrievalMethod: response.retrieval_method,
    riskLevel: mapRiskLevel(response.risk_level),
    ticketId: response.ticket_id ?? null,
    ticketStatus: response.ticket_status ?? null,
    ticketSubmission: response.ticket_submission ?? null,
    sources: response.sources ?? [],
    guidanceReferences: response.guidance_references,
    logId: response.log_id,
    question,
    trainingTaskId: response.training_task_id ?? training?.id,
    trainingTitle: training?.title
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms)
  })
}

function historyItemToAskResponse(item: AskHistoryItem): AskResponse {
  return {
    answer: item.answer,
    final_answer_type: item.final_answer_type || 'rag_answer',
    retrieval_method: item.retrieval_method || 'lexical_chunk',
    risk_level: item.risk_level,
    matched_chunk_ids: [],
    ticket_id: item.ticket_id,
    ticket_status: item.ticket_status,
    ticket_submission: item.ticket_submission,
    sources: item.sources ?? [],
    guidance_references: item.guidance_references,
    log_id: item.id,
    training_task_id: item.training_task_id
  }
}

async function trySyncAnswerFromHistory(conversationId: number, userId: number): Promise<AskResponse | null> {
  if (disposed) return null

  const delays = [1500, 2500, 4000]
  for (const delay of delays) {
    syncNotice.value = '回复生成较慢，正在重新同步，请稍等...'
    await sleep(delay)
    if (disposed || getOptionalUserId(authStore.user) !== userId) return null
    try {
      const [match] = await getAskHistory({ user_id: userId, limit: 1, conversation_id: conversationId })
      if (!disposed && match?.answer?.trim()) {
        return historyItemToAskResponse(match)
      }
    } catch {
      // A subsequent history request can still confirm the same submission.
    }
  }
  return null
}

async function sendMessage() {
  const text = inputText.value.trim()
  const userId = getOptionalUserId(authStore.user)
  if (!text || !userId || sending.value) return

  const context = contextSelected.value ? trainingContext.value : undefined
  inputText.value = ''
  sending.value = true
  syncNotice.value = ''
  const conversationId = (crypto.getRandomValues(new Uint32Array(1))[0] & 0x7fffffff) || 1

  messages.value.push({
    id: nextMessageId++,
    role: 'user',
    content: text,
    createdAt: isoNow(),
    trainingTitle: context?.title
  })
  void scheduleScrollToLatest(false)

  try {
    const response = await askQuestion({
      query: text,
      user_id: userId,
      conversation_id: conversationId,
      training_task_id: context?.id
    })
    if (!disposed) messages.value.push(buildAssistantMessage(response, text, undefined, context))
    contextSelected.value = false
  } catch {
    const synced = await trySyncAnswerFromHistory(conversationId, userId)
    if (disposed) return
    if (synced) {
      messages.value.push(buildAssistantMessage(synced, text, undefined, context))
      contextSelected.value = false
    } else {
      if (!inputText.value.trim()) inputText.value = text
      messages.value.push({
        id: nextMessageId++,
        role: 'assistant',
        content: '暂未收到这条问题的回复。你可以在历史中核对，或编辑后重试。',
        createdAt: isoNow(),
        isError: true
      })
    }
  } finally {
    sending.value = false
    syncNotice.value = ''
    if (!disposed) void scheduleScrollToLatest()
  }
}

const OFFICIAL_REFERENCE_HOSTS = new Set([
  'doi.org', 'www.nhs.uk', 'nhs.uk', 'pubmed.ncbi.nlm.nih.gov', 'pmc.ncbi.nlm.nih.gov',
  'www.nice.org.uk', 'nice.org.uk', 'orthoinfo.aaos.org', 'www.cuh.nhs.uk', 'www.cdc.gov'
])

function citationText(value?: string | null): string {
  const text = value?.trim() ?? ''
  return /file:\/\/|(?:^|[\s(])(?:\.?\.\/|\/|[a-z]:[\\/])/i.test(text) ? '' : text
}

function referenceDoi(reference: AskReference): string | undefined {
  const doi = reference.doi?.trim()
  return doi && /^10\.\d{4,9}\/[-a-z0-9._;()/:]+$/i.test(doi) ? doi : undefined
}

function referenceUrl(reference: AskReference): string | undefined {
  if (reference.url) {
    try {
      const url = new URL(reference.url)
      if (url.protocol === 'https:' && !url.username && !url.password && !url.port && OFFICIAL_REFERENCE_HOSTS.has(url.hostname)) {
        return url.href
      }
    } catch {
      // A valid DOI remains a portable citation when the saved link cannot be used.
    }
  }

  const doi = referenceDoi(reference)
  return doi ? `https://doi.org/${doi.split('/').map(part => encodeURIComponent(part)).join('/')}` : undefined
}

function referenceGroups(msg: ChatMessage) {
  const groups = (msg.sources ?? []).map(source => ({
    key: `${source.doc_id}-${source.chunk_id}`,
    title: citationText(source.title) || '训练营知识库',
    section: citationText(source.section_title),
    references: source.references
  }))
  if (msg.retrievalMethod === 'medical_assessment' && msg.guidanceReferences?.length) {
    groups.push({
      key: 'medical-guidance',
      title: '线下评估参考',
      section: '',
      references: msg.guidanceReferences
    })
  }
  return groups
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    void sendMessage()
  }
}

function onSuggestedQuestion(question: string) {
  if (sending.value) return
  const draft = inputText.value.trim()
  if (draft && draft !== question && !window.confirm('是否用这条例题替换当前草稿？')) return
  inputText.value = question
}
</script>

<template>
  <div class="chat-page-v3" data-chat-layout="v3">
    <div class="cv3-stack">
      <header class="cv3-head" aria-labelledby="cv3-title">
        <div class="cv3-head-lead">
          <span class="cv3-head-en">AI ASSISTANT · 康复陪伴</span>
          <h1 id="cv3-title" class="cv3-head-title">AI脚踝训练助手</h1>
        </div>
        <p class="cv3-head-sub">训练中有疑问，可以先问 AI助手</p>
      </header>

      <aside v-if="contextQuery !== undefined" class="cv3-context" aria-label="提问使用的训练上下文">
        <router-link :to="{ name: 'training-delivery' }">返回课程与训练</router-link>
        <p v-if="contextLoading" role="status">正在确认关联训练卡…</p>
        <p v-else-if="contextError" role="alert">{{ contextError }}</p>
        <template v-else-if="trainingContext">
          <p><strong>{{ contextSelected ? '本次将关联' : '可关联训练卡' }}</strong> · {{ trainingContext.title }}</p>
          <p v-if="!contextSelected">选择后，发送问题时会同时关联这张训练卡。</p>
          <button v-if="!contextSelected" type="button" :disabled="sending" @click="contextSelected = true">
            关联本次提问
          </button>
        </template>
        <button type="button" :disabled="sending" @click="removeTrainingContext">移除训练关联</button>
      </aside>

      <div class="cv3-risk" role="note">
        <span class="cv3-risk-dot" aria-hidden="true" />
        <p class="cv3-risk-txt">
          AI 建议不能替代医生或教练判断。若疼痛明显加重、持续肿胀或无法负重，请联系教练或医生；本对话不提供医学诊断。
        </p>
      </div>

      <p v-if="historyError" class="cv3-history-error" role="status">问答历史暂时无法加载。仍可发送新问题。</p>
      <div v-if="loading" class="cv3-skel">
        <LoadingSkeleton type="list" :lines="8" />
      </div>

      <div v-else class="cv3-chatbox">
        <div ref="messagesContainer" class="cv3-scroll">
          <div class="cv3-scroll-pad">
            <section class="cv3-intro" aria-label="AI助手引导">
              <MessageCircle
                :size="36"
                class="cv3-intro-ico"
                stroke-width="2"
                aria-hidden="true"
              />
              <h2 class="cv3-intro-h">AI助手</h2>
              <p class="cv3-intro-p">
                我是你的AI脚踝训练助手，可以帮你理解训练安排和恢复反馈。
              </p>
              <p class="cv3-intro-tip">可以先看看这些常见问题</p>
              <div class="cv3-chips" role="group" aria-label="建议问题">
                <button
                  v-for="question in SUGGESTED_QUESTIONS"
                  :key="question"
                  type="button"
                  class="cv3-chip"
                  :disabled="sending"
                  @click="onSuggestedQuestion(question)"
                >
                  {{ question }}
                </button>
              </div>
            </section>

            <div v-if="messages.length > 0 || sending" class="cv3-msgs">
              <div
                v-for="msg in messages"
                :key="msg.id"
                class="cv3-msg"
                :class="[
                  msg.role === 'user' ? 'cv3-msg--u' : 'cv3-msg--a',
                  {
                    'cv3-msg--hi': isRiskMessage(msg),
                    'cv3-msg--err': msg.isError
                  }
                ]"
              >
                <div v-if="isRiskMessage(msg)" class="cv3-risk-badge" role="status">
                  风险提醒
                </div>
                <p v-else-if="msg.retrievalMethod === 'medical_assessment'" class="cv3-medical-label">
                  建议线下评估
                </p>
                <div class="cv3-msg-row">
                  <div class="cv3-bubble">{{ getDisplayContent(msg) }}</div>
                </div>
                <p v-if="msg.role === 'user' && msg.trainingTitle" class="cv3-message-context">
                  关联训练 · {{ msg.trainingTitle }}
                </p>
                <time class="cv3-time" :datetime="msg.createdAt">
                  {{
                    msg.createdAt.length >= 16
                      ? msg.createdAt.slice(0, 16).replace('T', ' ')
                      : msg.createdAt
                  }}
                </time>
                <template v-if="msg.role === 'assistant' && !msg.isError">
                  <div v-if="msg.sources?.length || (msg.retrievalMethod === 'medical_assessment' && msg.guidanceReferences?.length)" class="cv3-sources">
                    <div v-if="msg.retrievalMethod === 'medical_assessment'">参考资料</div>
                    <div v-else-if="msg.retrievalMethod === 'education_local_qwen_grounded'">回答依据 · AI 整理</div>
                    <div v-else>回答依据</div>
                    <ul>
                      <li v-for="source in referenceGroups(msg)" :key="source.key">
                        {{ source.title }}<template v-if="source.section"> · {{ source.section }}</template>
                        <ul v-if="source.references?.length" class="cv3-references">
                          <li v-for="(reference, index) in source.references" :key="index">
                            <a
                              v-if="referenceUrl(reference)"
                              :href="referenceUrl(reference)"
                              target="_blank"
                              rel="noopener noreferrer"
                            >{{ citationText(reference.title) || '查看原始来源' }}</a>
                            <span v-else>{{ citationText(reference.title) || '参考资料' }}</span>
                            <template v-if="citationText(reference.locator)"> · {{ citationText(reference.locator) }}</template>
                            <template v-else-if="reference.pdf_page_start">
                              · 第 {{ reference.pdf_page_start }}<template v-if="reference.pdf_page_end && reference.pdf_page_end !== reference.pdf_page_start">–{{ reference.pdf_page_end }}</template> 页
                            </template>
                            <template v-if="referenceDoi(reference)"> · DOI {{ referenceDoi(reference) }}</template>
                          </li>
                        </ul>
                      </li>
                    </ul>
                  </div>
                  <div class="cv3-foot">{{ disclaimer }}</div>
                  <RiskAlert
                    v-if="isRiskMessage(msg)"
                    :level="msg.riskLevel || 'medium'"
                    :message="riskCoachNotice(msg)"
                    class="cv3-alert mt-sm"
                  />
                  <RouterLink
                    v-if="msg.ticketId"
                    class="cv3-ticket-link"
                    :to="{ name: 'tickets', query: { ticket: msg.ticketId } }"
                  >{{ msg.retrievalMethod === 'coach_review' ? '查看复核工单' : '查看工单' }}</RouterLink>
                  <CoachReviewRequest
                    v-else-if="msg.retrievalMethod === 'coach_review' && msg.logId && msg.question"
                    :log-id="msg.logId"
                    :question="msg.question"
                    :task-id="msg.trainingTaskId"
                    :task-title="msg.trainingTitle"
                  />
                </template>
              </div>

              <div v-if="sending" class="cv3-msg cv3-msg--a cv3-ai-typing">
                <p class="cv3-ai-typing-label" role="status">
                  {{ syncNotice || 'AI 正在生成回复' }}
                </p>
                <div class="cv3-ai-typing-bubble" aria-hidden="true">
                  <span /><span /><span />
                </div>
              </div>
            </div>
            <div ref="chatBottomRef" class="cv3-scroll-anchor" aria-hidden="true" />
          </div>
        </div>

        <footer class="cv3-dock">
          <div class="cv3-input-row">
            <textarea
              v-model="inputText"
              class="cv3-ta"
              placeholder="描述你的疼痛、肿胀或训练疑问"
              aria-label="输入训练问题"
              rows="1"
              @keydown="handleKeydown"
            />
            <button
              type="button"
              class="cv3-send"
              :disabled="!inputText.trim() || sending"
              aria-label="发送"
              @click="sendMessage()"
            >
              <Send :size="20" stroke-width="2.25" />
            </button>
          </div>
        </footer>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* v3：浅色对话工具页，全新类名前缀，避免与历史样式/缓存 chunk 混淆 */

.chat-page-v3 {
  display: flex;
  flex-direction: column;
  align-items: center;
  box-sizing: border-box;
  width: 100%;
  max-width: 100%;
  overflow-x: hidden;
  margin: 0;
  padding: var(--spacing-24, 24px) var(--spacing-16, 16px) 0;
  min-height: calc(100dvh - 64px);
  height: calc(100dvh - 64px);
  min-height: calc(100vh - 64px);
  height: calc(100vh - 64px);
  background-color: #f4f7f2;
  background-image: radial-gradient(
      55% 40% at 50% 0%,
      rgba(22, 101, 52, 0.06) 0%,
      transparent 58%
    ),
    radial-gradient(
      50% 35% at 100% 100%,
      rgba(193, 242, 77, 0.055) 0%,
      transparent 52%
    ),
    radial-gradient(
      45% 30% at 0% 100%,
      rgba(15, 80, 50, 0.04) 0%,
      transparent 50%
    );
}

.cv3-stack {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  min-width: 0;
  height: 100%;
  width: min(1200px, calc(100% - 48px));
  max-width: 1200px;
  margin-left: auto;
  margin-right: auto;
  box-sizing: border-box;
  gap: 8px;
}

/* 标题卡：左右两栏，与主卡同宽；禁止撑破视口 */
.cv3-head {
  flex-shrink: 0;
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: clamp(12px, 2vw, 24px);
  padding: 10px clamp(14px, 2vw, 22px) 12px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid rgba(22, 83, 48, 0.16);
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.85) inset,
    0 10px 32px -22px rgba(15, 45, 28, 0.12);
  min-width: 0;
}

.cv3-head-lead {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  flex: 0 1 48%;
  min-width: 0;
  max-width: 48%;
}

.cv3-head-en {
  display: block;
  font-family: ui-sans-serif, system-ui, sans-serif;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: rgba(22, 101, 52, 0.38);
  margin-bottom: 4px;
}

.cv3-head-title {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(20px, 2.1vw, 26px);
  font-weight: 900;
  letter-spacing: -0.03em;
  line-height: 1.18;
  color: #0a1f12;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.cv3-head-sub {
  margin: 0;
  flex: 1 1 0;
  min-width: 0;
  max-width: 52%;
  font-family: var(--font-cn-display);
  font-size: clamp(12px, 1.05vw, 14px);
  font-weight: 500;
  line-height: 1.5;
  color: rgba(21, 64, 42, 0.62);
  text-align: right;
  align-self: center;
  white-space: normal;
  overflow-wrap: break-word;
  word-break: break-word;
}

/* 紧凑风险提示条（与主卡同宽） */
.cv3-risk {
  flex-shrink: 0;
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 7px clamp(12px, 1.8vw, 18px);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(22, 83, 48, 0.14);
  box-shadow: 0 4px 18px -12px rgba(15, 45, 28, 0.1);
  min-width: 0;
}

.cv3-risk-dot {
  flex-shrink: 0;
  width: 6px;
  height: 6px;
  margin-top: 5px;
  border-radius: 99px;
  background: var(--color-sport-lime, #c1f24d);
  box-shadow: 0 0 0 2px rgba(193, 242, 77, 0.25);
}

.cv3-risk-txt {
  margin: 0;
  font-family: var(--font-cn-display);
  font-size: clamp(10px, 0.95vw, 11px);
  font-weight: 500;
  line-height: 1.5;
  color: rgba(21, 64, 42, 0.76);
  min-width: 0;
  overflow-wrap: break-word;
  word-break: break-word;
}

.cv3-skel {
  flex: 1;
  min-height: 0;
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  border-radius: 18px;
  padding: clamp(16px, 2vw, 24px);
  background: #fff;
  border: 1px solid rgba(22, 83, 48, 0.12);
}

/* 大聊天主卡：与 stack 同宽，占满剩余可视高度 */
.cv3-chatbox {
  flex: 1 1 auto;
  min-height: 0;
  min-width: 0;
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  border-radius: 18px;
  background: #fff;
  border: 1px solid rgba(22, 83, 48, 0.14);
  box-shadow: 0 12px 40px -20px rgba(12, 40, 24, 0.2);
  overflow: hidden;
}

.cv3-scroll {
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: rgba(22, 101, 52, 0.2) transparent;
}

.cv3-scroll::-webkit-scrollbar {
  width: 5px;
}

.cv3-scroll::-webkit-scrollbar-track {
  margin: 10px 0;
  background: transparent;
}

.cv3-scroll::-webkit-scrollbar-thumb {
  background: rgba(22, 101, 52, 0.14);
  border-radius: 99px;
  border: 2px solid transparent;
  background-clip: padding-box;
}

.cv3-scroll::-webkit-scrollbar-thumb:hover {
  background: rgba(22, 101, 52, 0.24);
  background-clip: padding-box;
}

.cv3-scroll-pad {
  padding: clamp(14px, 1.8vw, 22px) clamp(12px, 1.8vw, 22px)
    clamp(10px, 1.2vw, 16px);
  box-sizing: border-box;
  max-width: 100%;
  min-width: 0;
}

.cv3-scroll-anchor {
  height: 1px;
  width: 100%;
  flex-shrink: 0;
  pointer-events: none;
}

.cv3-intro {
  text-align: center;
  padding: 20px 12px 16px;
  border-radius: 12px;
  background: #f9fbf9;
  border: 1px dashed rgba(22, 101, 52, 0.12);
  max-width: 100%;
  box-sizing: border-box;
}

.cv3-intro-ico {
  color: rgba(22, 101, 52, 0.35);
  margin-bottom: 8px;
}

.cv3-intro-h {
  margin: 0 0 6px;
  font-family: var(--font-cn-display);
  font-size: 16px;
  font-weight: 800;
  color: #166534;
}

.cv3-intro-p {
  margin: 0 auto 4px;
  max-width: min(760px, 100%);
  font-size: 13px;
  line-height: 1.55;
  color: rgba(21, 64, 42, 0.72);
}

@media (min-width: 769px) {
  .cv3-intro-p {
    white-space: nowrap;
  }
}

.cv3-intro-tip {
  margin: 0 0 12px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: rgba(22, 101, 52, 0.38);
}

.cv3-chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.cv3-chip {
  appearance: none;
  padding: 8px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: #14532d;
  background: #fff;
  border: 1px solid rgba(34, 197, 94, 0.25);
  cursor: pointer;
  max-width: 100%;
}

.cv3-chip:hover:not(:disabled) {
  border-color: rgba(193, 242, 77, 0.55);
}

.cv3-chip:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.cv3-msgs {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  max-width: 100%;
  margin-top: 12px;
}

.cv3-msg {
  display: flex;
  flex-direction: column;
  min-width: 0;
  max-width: 100%;
}

.cv3-msg--u {
  align-self: flex-end;
  align-items: flex-end;
  max-width: min(58%, 100%);
}

.cv3-msg--a {
  align-self: flex-start;
  align-items: flex-start;
  max-width: min(70%, 100%);
}

.cv3-msg-row {
  width: 100%;
  max-width: 100%;
  min-width: 0;
  display: flex;
  justify-content: flex-end;
  box-sizing: border-box;
}

.cv3-msg--a .cv3-msg-row {
  justify-content: flex-start;
}

.cv3-bubble {
  max-width: 100%;
  box-sizing: border-box;
  padding: 12px clamp(14px, 1.6vw, 20px);
  border-radius: 16px;
  font-size: clamp(14px, 1.05vw, 15px);
  font-weight: 500;
  line-height: 1.58;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.cv3-msg--u .cv3-bubble {
  background: linear-gradient(135deg, #050805 0%, #07100a 38%, #0f2418 100%);
  color: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(34, 197, 94, 0.22);
  box-shadow: 0 10px 28px -14px rgba(0, 0, 0, 0.55),
    0 0 0 1px rgba(193, 242, 77, 0.07);
}

.cv3-msg--a .cv3-bubble {
  background: #f0fdf4;
  color: rgba(15, 45, 30, 0.95);
  border: 1px solid rgba(34, 197, 94, 0.16);
}

.cv3-msg--hi .cv3-bubble {
  border: 2px solid rgba(202, 138, 4, 0.5);
  background: #fffbeb;
}

.cv3-msg--err .cv3-bubble {
  background: #fef2f2;
  border: 1px solid rgba(220, 38, 38, 0.25);
  color: #991b1b;
}

.cv3-medical-label {
  align-self: flex-start;
  margin: 0 0 4px;
  padding: 3px 9px;
  border-radius: 999px;
  color: #36504f;
  background: #edf3f2;
  font-size: .75rem;
  font-weight: 700;
}

.cv3-risk-badge {
  margin-bottom: 4px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #92400e;
  background: rgba(251, 191, 36, 0.22);
  border: 1px solid rgba(202, 138, 4, 0.35);
}

.cv3-time {
  margin-top: 3px;
  font-size: 9px;
  color: rgba(22, 101, 52, 0.28);
}

.cv3-sources,
.cv3-ticket-link {
  margin-top: 6px;
  font-size: 0.8125rem;
}

.cv3-sources ul {
  margin: 3px 0;
  padding-inline-start: 1.25em;
}

.cv3-ticket-link {
  display: inline-block;
  text-decoration: underline;
}

.cv3-foot {
  margin-top: 6px;
  padding: 8px 10px;
  font-size: 10px;
  line-height: 1.45;
  color: rgba(21, 64, 42, 0.62);
  background: rgba(240, 253, 244, 0.8);
  border-radius: 10px;
  border: 1px solid rgba(34, 197, 94, 0.1);
  max-width: 100%;
}

.cv3-alert {
  margin-top: 8px;
  width: 100%;
}

.cv3-ai-typing {
  align-self: flex-start;
  max-width: min(100%, 320px);
  margin: 12px 0 8px;
}

.cv3-ai-typing-label {
  margin: 0 0 8px 2px;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.4;
  letter-spacing: 0;
  color: rgba(58, 91, 71, 0.72);
}

.cv3-ai-typing-bubble {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 10px 18px;
  border-radius: 999px;
  background: #ecfff3;
  border: 1px solid rgba(116, 207, 148, 0.28);
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.65) inset;
}

.cv3-ai-typing-bubble span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: rgba(58, 91, 71, 0.42);
  animation: cv3-ai-typing-dot 1.3s infinite;
}

.cv3-ai-typing-bubble span:nth-child(2) {
  animation-delay: 0.15s;
}

.cv3-ai-typing-bubble span:nth-child(3) {
  animation-delay: 0.3s;
}

@keyframes cv3-ai-typing-dot {
  0%,
  60%,
  100% {
    opacity: 0.35;
    transform: translateY(0);
  }
  30% {
    opacity: 1;
    transform: translateY(-4px);
  }
}

.cv3-dock {
  flex-shrink: 0;
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  padding: 10px clamp(12px, 1.8vw, 22px) calc(10px + env(safe-area-inset-bottom, 0));
  background: linear-gradient(180deg, #f5f9f6 0%, #eef3ee 100%);
  border-top: 1px solid rgba(22, 83, 48, 0.1);
  min-width: 0;
}

.cv3-context {
  display: flex;
  align-items: center;
  gap: 6px 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border: 1px solid #b8d4c0;
  border-radius: 10px;
  background: #f5f9f6;
  color: #174831;
  font-size: .875rem;
}

.cv3-context p, .cv3-message-context, .cv3-history-error { margin: 0; color: inherit; }
.cv3-context a, .cv3-references a { color: inherit; text-decoration: underline; }
.cv3-context button {
  min-height: 40px;
  padding: 4px 9px;
  border: 1px solid #a5bcae;
  border-radius: 7px;
  color: inherit;
  background: #fff;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.cv3-context button:disabled { opacity: .6; cursor: not-allowed; }
.cv3-message-context { font-size: .8125rem; overflow-wrap: anywhere; }
.cv3-references { padding-inline-start: 1.2em; overflow-wrap: anywhere; }

.cv3-input-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
}

.cv3-ta {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  max-height: 120px;
  padding: 11px clamp(12px, 1.6vw, 18px);
  font-size: clamp(14px, 1.05vw, 15px);
  font-weight: 500;
  color: rgba(15, 45, 30, 0.95);
  background: #fff;
  border: 1px solid rgba(22, 83, 48, 0.14);
  border-radius: 14px;
  resize: none;
  box-sizing: border-box;
}

.cv3-ta::placeholder {
  color: rgba(22, 101, 52, 0.35);
}

.cv3-ta:focus {
  outline: none;
  border-color: rgba(34, 197, 94, 0.45);
  box-shadow: 0 0 0 2px rgba(193, 242, 77, 0.12);
}

.cv3-send {
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 12px;
  cursor: pointer;
  color: #0a0a0a;
  background: linear-gradient(
    135deg,
    var(--color-sport-lime, #c1f24d) 0%,
    #bef264 50%,
    #86efac 100%
  );
  box-shadow: 0 8px 18px -8px rgba(22, 101, 52, 0.35);
  box-sizing: border-box;
}

.cv3-send:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.mt-sm {
  margin-top: var(--spacing-12, 12px);
}

@media (max-width: 768px) {
  .chat-page-v3 {
    margin: 0;
    padding: var(--spacing-16, 16px) var(--spacing-12, 12px) 0;
  }

  .cv3-stack {
    width: min(1200px, calc(100% - 24px));
    max-width: 100%;
    margin-left: auto;
    margin-right: auto;
    gap: 6px;
  }

  .cv3-head {
    flex-direction: column;
    align-items: stretch;
    padding: 8px 14px 10px;
    gap: 8px;
  }

  .cv3-head-lead {
    flex: none;
    max-width: 100%;
  }

  .cv3-head-sub {
    flex: none;
    max-width: 100%;
    min-width: 0;
    text-align: left;
    align-self: stretch;
  }

  .cv3-head-title {
    font-size: clamp(17px, 4.2vw, 20px);
  }

  .cv3-risk-txt {
    font-size: 9px;
  }

  .cv3-scroll-pad {
    padding-left: 12px;
    padding-right: 12px;
  }

  .cv3-msg--u {
    max-width: min(88%, 100%);
  }

  .cv3-msg--a {
    max-width: min(92%, 100%);
  }

  .cv3-dock {
    padding-left: 12px;
    padding-right: 12px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .cv3-ai-typing-bubble span {
    animation: none !important;
    opacity: 0.5;
  }
}
</style>
