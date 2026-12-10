<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import EmptyState from '@/components/common/EmptyState.vue'
import CoachDarkSelect from '@/components/common/CoachDarkSelect.vue'
import {
  buildKnowledgeListParams,
  listKnowledgeDocs,
  uploadKnowledgeDoc,
  getKnowledgeDoc,
  deleteKnowledgeDoc,
  reindexKnowledgeDoc,
  restoreKnowledgeDoc,
} from '@/api/knowledge'
import type { KnowledgeDocDetail, KnowledgeDocListItem } from '@/api/types'

const LOADING_DELAY_MS = 300
const MARKDOWN_SUFFIXES = ['.md', '.markdown']

const DOC_TYPE_OPTIONS = [
  { value: 'all', label: '全部类型' },
  { value: 'general', label: '通用资料' },
  { value: 'faq', label: 'FAQ' },
  { value: 'stage', label: '阶段标准' },
  { value: 'exercise', label: '动作库' },
  { value: 'risk', label: '风险提示' },
  { value: 'rule', label: '训练营规则' },
  { value: 'eval', label: '评测资料' },
]

const STATUS_OPTIONS = [
  { value: 'all', label: '全部状态' },
  { value: 'indexed', label: '已索引' },
  { value: 'processing', label: '处理中' },
  { value: 'failed', label: '失败' },
  { value: 'deleted', label: '已删除' },
]

const STATUS_LABELS: Record<string, string> = {
  indexed: '已索引',
  uploaded: '处理中',
  processing: '处理中',
  failed: '失败',
  deleted: '已删除',
}

const INDEXED_VISIBLE_FILTERS = new Set(['all', 'indexed'])

const DOC_TYPE_LABELS: Record<string, string> = {
  general: '通用资料',
  faq: 'FAQ',
  stage: '阶段标准',
  exercise: '动作库',
  risk: '风险提示',
  rule: '训练营规则',
  eval: '评测资料',
}

const listLoading = ref(true)
const showListLoading = ref(false)
let listLoadingTimer: ReturnType<typeof setTimeout> | undefined

const uploadLoading = ref(false)
const detailLoading = ref(false)
const reindexingId = ref<number | null>(null)
const restoringId = ref<number | null>(null)
const deletingId = ref<number | null>(null)

const errorMessage = ref('')
const successMessage = ref('')
let messageTimer: ReturnType<typeof setTimeout> | undefined

const docs = ref<KnowledgeDocListItem[]>([])
const listTotal = ref(0)

const searchQuery = ref('')
const statusFilter = ref('all')
const docTypeFilter = ref('all')

const showUploadModal = ref(false)
const uploadTitle = ref('')
const uploadDocType = ref('general')
const uploadFile = ref<File | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)

const showDetailModal = ref(false)
const detailDoc = ref<KnowledgeDocDetail | null>(null)
const detailDocId = ref<number | null>(null)

function docTypeLabel(value: string) {
  return DOC_TYPE_LABELS[value] || value
}

function statusLabel(value: string) {
  return STATUS_LABELS[value] || value
}

function normalizeStatusFilter(value: string) {
  if (value === 'uploaded') return 'all'
  return STATUS_OPTIONS.some((opt) => opt.value === value) ? value : 'all'
}

function ensureIndexedDocsVisible() {
  if (!INDEXED_VISIBLE_FILTERS.has(statusFilter.value)) {
    statusFilter.value = 'all'
  }
}

function needsRestore(doc: { status: string; enabled: boolean }) {
  return doc.status === 'deleted' || !doc.enabled
}

function indexActionLabel(doc: { status: string; enabled: boolean }) {
  return needsRestore(doc) ? '恢复入库' : '重新索引'
}

function indexActionLoading(docId: number) {
  return reindexingId.value === docId || restoringId.value === docId
}

function formatDate(value: string | null | undefined) {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  return d.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function extractErrorMessage(err: unknown, fallback: string) {
  if (err && typeof err === 'object' && 'response' in err) {
    const data = (err as { response?: { data?: { detail?: string | unknown } } }).response?.data
    if (typeof data?.detail === 'string') return data.detail
    if (Array.isArray(data?.detail)) {
      return data.detail.map((x: { msg?: string }) => x.msg || '').filter(Boolean).join('；') || fallback
    }
  }
  if (err instanceof Error && err.message) return err.message
  return fallback
}

function showError(msg: string) {
  errorMessage.value = msg
  successMessage.value = ''
  if (messageTimer) clearTimeout(messageTimer)
  messageTimer = setTimeout(() => {
    errorMessage.value = ''
  }, 8000)
}

function showSuccess(msg: string) {
  successMessage.value = msg
  errorMessage.value = ''
  if (messageTimer) clearTimeout(messageTimer)
  messageTimer = setTimeout(() => {
    successMessage.value = ''
  }, 6000)
}

function beginListLoading() {
  listLoading.value = true
  showListLoading.value = false
  if (listLoadingTimer) clearTimeout(listLoadingTimer)
  listLoadingTimer = setTimeout(() => {
    if (listLoading.value) showListLoading.value = true
  }, LOADING_DELAY_MS)
}

function endListLoading() {
  listLoading.value = false
  showListLoading.value = false
  if (listLoadingTimer) {
    clearTimeout(listLoadingTimer)
    listLoadingTimer = undefined
  }
}

async function fetchDocs() {
  beginListLoading()
  try {
    const params = buildKnowledgeListParams({
      status: statusFilter.value,
      doc_type: docTypeFilter.value,
      limit: 50,
      offset: 0,
    })
    const data = await listKnowledgeDocs(params)
    docs.value = data.items
    listTotal.value = data.total
  } catch (err) {
    showError(extractErrorMessage(err, '文档列表加载失败，请稍后重试'))
    docs.value = []
    listTotal.value = 0
  } finally {
    endListLoading()
  }
}

const filteredDocs = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return docs.value
  return docs.value.filter(
    (d) =>
      d.title.toLowerCase().includes(q) ||
      d.filename.toLowerCase().includes(q),
  )
})

function isMarkdownFile(file: File) {
  const name = file.name.toLowerCase()
  return MARKDOWN_SUFFIXES.some((s) => name.endsWith(s))
}

function openUploadModal() {
  uploadTitle.value = ''
  uploadDocType.value = 'general'
  uploadFile.value = null
  if (fileInputRef.value) fileInputRef.value.value = ''
  showUploadModal.value = true
}

function closeUploadModal() {
  if (uploadLoading.value) return
  showUploadModal.value = false
}

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) {
    uploadFile.value = null
    return
  }
  if (!isMarkdownFile(file)) {
    uploadFile.value = null
    input.value = ''
    showError('仅支持 .md 或 .markdown 文件')
    return
  }
  uploadFile.value = file
  if (!uploadTitle.value.trim()) {
    uploadTitle.value = file.name.replace(/\.(md|markdown)$/i, '')
  }
}

async function submitUpload() {
  const file =
    uploadFile.value ?? fileInputRef.value?.files?.[0] ?? null
  if (!file) {
    showError('请先选择 Markdown 文件')
    return
  }
  if (!isMarkdownFile(file)) {
    showError('仅支持 .md 或 .markdown 文件')
    return
  }

  uploadLoading.value = true
  errorMessage.value = ''
  try {
    const result = await uploadKnowledgeDoc({
      file,
      title: uploadTitle.value.trim() || undefined,
      doc_type: uploadDocType.value || 'general',
      created_by: 'coach',
    })
    showSuccess(
      `上传成功：${statusLabel(result.status)}，共 ${result.chunk_count} 个切片`,
    )
    showUploadModal.value = false
    ensureIndexedDocsVisible()
    await fetchDocs()
  } catch (err) {
    showError(extractErrorMessage(err, '上传失败，请检查文件后重试'))
  } finally {
    uploadLoading.value = false
  }
}

async function loadDetail(docId: number) {
  detailLoading.value = true
  detailDocId.value = docId
  showDetailModal.value = true
  detailDoc.value = null
  try {
    detailDoc.value = await getKnowledgeDoc(docId)
  } catch (err) {
    showError(extractErrorMessage(err, '文档详情加载失败'))
    showDetailModal.value = false
    detailDocId.value = null
  } finally {
    detailLoading.value = false
  }
}

function closeDetailModal() {
  if (detailLoading.value) return
  showDetailModal.value = false
  detailDoc.value = null
  detailDocId.value = null
}

async function handleReindex(doc: { id: number; title: string; status?: string; enabled?: boolean }) {
  if (needsRestore({ status: doc.status ?? 'indexed', enabled: doc.enabled ?? true })) {
    await handleRestore(doc)
    return
  }
  if (
    !confirm(
      `确定重新索引「${doc.title}」？\n将按当前内容重新切片并更新索引。`,
    )
  ) {
    return
  }
  reindexingId.value = doc.id
  try {
    const result = await reindexKnowledgeDoc(doc.id)
    showSuccess(`重新索引成功，共 ${result.chunk_count} 个切片`)
    await fetchDocs()
    if (detailDocId.value === doc.id) {
      await loadDetail(doc.id)
    }
  } catch (err) {
    showError(extractErrorMessage(err, '重新索引失败，请稍后重试'))
  } finally {
    reindexingId.value = null
  }
}

async function handleRestore(doc: { id: number; title: string }) {
  if (
    !confirm(
      `确定恢复入库「${doc.title}」？\n恢复后文档将重新进入 AI 问答检索。`,
    )
  ) {
    return
  }
  restoringId.value = doc.id
  try {
    const result = await restoreKnowledgeDoc(doc.id)
    showSuccess(`恢复入库成功，共 ${result.chunk_count} 个切片`)
    ensureIndexedDocsVisible()
    await fetchDocs()
    if (detailDocId.value === doc.id) {
      await loadDetail(doc.id)
    }
  } catch (err) {
    showError(extractErrorMessage(err, '恢复入库失败，请稍后重试'))
  } finally {
    restoringId.value = null
  }
}

async function handleDelete(doc: { id: number; title: string }) {
  if (
    !confirm(
      `确定删除「${doc.title}」？\n删除后默认列表不再显示，后端仍会保留记录。`,
    )
  ) {
    return
  }
  deletingId.value = doc.id
  try {
    await deleteKnowledgeDoc(doc.id)
    showSuccess('文档已软删除')
    if (detailDocId.value === doc.id) {
      closeDetailModal()
    }
    await fetchDocs()
  } catch (err) {
    showError(extractErrorMessage(err, '删除失败，请稍后重试'))
  } finally {
    deletingId.value = null
  }
}

function onFilterChange() {
  fetchDocs()
}

onMounted(() => {
  statusFilter.value = normalizeStatusFilter(statusFilter.value)
  fetchDocs()
})

onUnmounted(() => {
  if (listLoadingTimer) clearTimeout(listLoadingTimer)
  if (messageTimer) clearTimeout(messageTimer)
})
</script>

<template>
  <div class="clp-page">
    <div class="clp-inner">
      <div class="clp-page-header">
        <div class="clp-header-info">
          <h2 class="clp-subtitle">知识库管理</h2>
          <p class="clp-desc">
            上传和维护训练营 Markdown 康复资料，供 AI 问答和 RAG 检索使用。
          </p>
        </div>
        <button
          type="button"
          class="clp-btn clp-btn-primary"
          :disabled="uploadLoading"
          @click="openUploadModal"
        >
          + 上传 Markdown
        </button>
      </div>

      <p
        v-if="errorMessage"
        class="clp-banner clp-banner-error"
        role="alert"
      >
        {{ errorMessage }}
      </p>
      <p
        v-if="successMessage"
        class="clp-banner clp-banner-success"
        role="status"
      >
        {{ successMessage }}
      </p>

      <div class="clp-filters">
        <input
          v-model="searchQuery"
          type="text"
          class="clp-input clp-input-grow"
          placeholder="搜索标题或文件名..."
        />
        <CoachDarkSelect
          v-model="statusFilter"
          :options="STATUS_OPTIONS"
          @update:model-value="onFilterChange"
        />
        <CoachDarkSelect
          v-model="docTypeFilter"
          :options="DOC_TYPE_OPTIONS"
          @update:model-value="onFilterChange"
        />
        <button
          type="button"
          class="clp-btn clp-btn-ghost"
          :disabled="listLoading"
          @click="fetchDocs"
        >
          刷新
        </button>
      </div>

      <p class="clp-meta">
        共 {{ searchQuery.trim() ? filteredDocs.length : listTotal }} 篇文档
        <span v-if="searchQuery.trim() && listTotal > filteredDocs.length">
          （当前筛选 {{ listTotal }} 篇，搜索命中 {{ filteredDocs.length }} 篇）
        </span>
      </p>

      <div v-if="showListLoading" class="coach-loading-soft" aria-live="polite">
        加载中...
      </div>

      <template v-else-if="!listLoading">
        <div v-if="filteredDocs.length > 0" class="clp-entries">
          <article
            v-for="doc in filteredDocs"
            :key="doc.id"
            class="clp-entry-card clp-doc-card"
          >
            <div class="clp-entry-head">
              <div class="clp-doc-badges">
                <span class="clp-entry-category">{{ docTypeLabel(doc.doc_type) }}</span>
                <span class="clp-status-badge" :data-status="doc.status">{{ statusLabel(doc.status) }}</span>
                <span v-if="!doc.enabled" class="clp-status-badge clp-badge-muted">已禁用</span>
              </div>
              <div class="clp-doc-actions">
                <button
                  type="button"
                  class="clp-btn clp-btn-ghost clp-btn-sm"
                  @click="loadDetail(doc.id)"
                >
                  查看详情
                </button>
                <button
                  type="button"
                  class="clp-btn clp-btn-ghost clp-btn-sm"
                  :disabled="indexActionLoading(doc.id) || deletingId === doc.id"
                  @click="handleReindex(doc)"
                >
                  {{ indexActionLoading(doc.id) ? '处理中...' : indexActionLabel(doc) }}
                </button>
                <button
                  type="button"
                  class="clp-entry-delete clp-entry-delete-visible"
                  :disabled="deletingId === doc.id || indexActionLoading(doc.id)"
                  @click="handleDelete(doc)"
                >
                  {{ deletingId === doc.id ? '删除中...' : '删除' }}
                </button>
              </div>
            </div>

            <h3 class="clp-entry-question">{{ doc.title }}</h3>
            <p class="clp-doc-filename">{{ doc.filename }}</p>

            <dl class="clp-doc-meta-grid">
              <div><dt>切片数</dt><dd>{{ doc.chunk_count }}</dd></div>
              <div><dt>版本</dt><dd>{{ doc.version }}</dd></div>
              <div><dt>创建人</dt><dd>{{ doc.created_by || '—' }}</dd></div>
              <div><dt>创建时间</dt><dd>{{ formatDate(doc.created_at) }}</dd></div>
              <div><dt>更新时间</dt><dd>{{ formatDate(doc.updated_at) }}</dd></div>
            </dl>
          </article>
        </div>

        <EmptyState
          v-else
          title="暂无知识库文档"
          description="点击「上传 Markdown」添加训练营康复资料"
        />
      </template>

      <!-- Upload modal -->
      <div v-if="showUploadModal" class="clp-modal-overlay" @click="closeUploadModal">
        <div class="clp-modal" @click.stop>
          <div class="clp-modal-head">
            <h3 class="clp-modal-title">上传 Markdown 文档</h3>
            <button
              type="button"
              class="clp-modal-close"
              :disabled="uploadLoading"
              @click="closeUploadModal"
            >
              ×
            </button>
          </div>
          <div class="clp-modal-body">
            <div class="clp-form-group">
              <label class="clp-form-label">文件 *（.md / .markdown）</label>
              <input
                ref="fileInputRef"
                type="file"
                accept=".md,.markdown,text/markdown"
                class="clp-file-input"
                :disabled="uploadLoading"
                @change="onFileChange"
              />
              <p v-if="uploadFile" class="clp-file-hint">已选择：{{ uploadFile.name }}</p>
            </div>
            <div class="clp-form-group">
              <label class="clp-form-label">标题（可选）</label>
              <input
                v-model="uploadTitle"
                type="text"
                class="clp-input clp-input-full"
                placeholder="默认使用文件名"
                :disabled="uploadLoading"
              />
            </div>
            <div class="clp-form-group">
              <label class="clp-form-label">文档类型</label>
              <select
                v-model="uploadDocType"
                class="clp-select clp-select-full"
                :disabled="uploadLoading"
              >
                <option
                  v-for="opt in DOC_TYPE_OPTIONS.filter((o) => o.value !== 'all')"
                  :key="opt.value"
                  :value="opt.value"
                >
                  {{ opt.label }}
                </option>
              </select>
            </div>
          </div>
          <div class="clp-modal-foot">
            <button
              type="button"
              class="clp-btn clp-btn-ghost"
              :disabled="uploadLoading"
              @click="closeUploadModal"
            >
              取消
            </button>
            <button
              type="button"
              class="clp-btn clp-btn-primary"
              :disabled="uploadLoading || !uploadFile"
              @click="submitUpload"
            >
              {{ uploadLoading ? '上传中...' : '上传' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Detail modal -->
      <div v-if="showDetailModal" class="clp-modal-overlay" @click="closeDetailModal">
        <div class="clp-modal clp-modal-wide" @click.stop>
          <div class="clp-modal-head">
            <h3 class="clp-modal-title">
              {{ detailDoc?.title || '文档详情' }}
            </h3>
            <button
              type="button"
              class="clp-modal-close"
              :disabled="detailLoading"
              @click="closeDetailModal"
            >
              ×
            </button>
          </div>
          <div class="clp-modal-body clp-detail-body">
            <div v-if="detailLoading" class="coach-loading-soft">详情加载中...</div>
            <template v-else-if="detailDoc">
              <dl class="clp-detail-meta">
                <div><dt>文件名</dt><dd>{{ detailDoc.filename }}</dd></div>
                <div><dt>状态</dt><dd>{{ statusLabel(detailDoc.status) }}</dd></div>
                <div><dt>类型</dt><dd>{{ docTypeLabel(detailDoc.doc_type) }}</dd></div>
                <div><dt>切片数</dt><dd>{{ detailDoc.chunk_count }}</dd></div>
              </dl>

              <h4 class="clp-detail-section-title">正文预览</h4>
              <pre class="clp-content-preview">{{ detailDoc.content || '（无正文）' }}</pre>

              <h4 class="clp-detail-section-title">
                切片列表（{{ detailDoc.chunks.length }}）
              </h4>
              <div class="clp-chunks">
                <div
                  v-for="chunk in detailDoc.chunks"
                  :key="chunk.id"
                  class="clp-chunk-card"
                >
                  <div class="clp-chunk-head">
                    <span>#{{ chunk.chunk_index }}</span>
                    <span v-if="chunk.section_title">{{ chunk.section_title }}</span>
                  </div>
                  <pre class="clp-chunk-text">{{ chunk.chunk_text }}</pre>
                </div>
              </div>
            </template>
          </div>
          <div v-if="detailDoc && !detailLoading" class="clp-modal-foot">
            <button
              type="button"
              class="clp-btn clp-btn-ghost"
              :disabled="indexActionLoading(detailDoc.id)"
              @click="handleReindex(detailDoc)"
            >
              {{ indexActionLoading(detailDoc.id) ? '处理中...' : indexActionLabel(detailDoc) }}
            </button>
            <button
              type="button"
              class="clp-entry-delete clp-entry-delete-visible"
              :disabled="deletingId === detailDoc.id || indexActionLoading(detailDoc.id)"
              @click="handleDelete({ id: detailDoc.id, title: detailDoc.title })"
            >
              {{ deletingId === detailDoc.id ? '删除中...' : '删除' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.clp-page {
  width: 100%;
  display: flex;
  justify-content: center;
  font-family: inherit;
  box-sizing: border-box;
}

.clp-inner {
  width: min(1320px, calc(100% - 96px));
  max-width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
}

.clp-page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 24px;
}

.clp-subtitle {
  font-size: 20px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0 0 6px;
  font-family: inherit;
}

.clp-desc {
  font-size: 14px;
  color: #64748b;
  margin: 0;
}

.clp-banner {
  margin: 0 0 16px;
  padding: 12px 16px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.5;
}

.clp-banner-error {
  color: #fecaca;
  background: rgba(248, 113, 113, 0.12);
  border: 1px solid rgba(248, 113, 113, 0.35);
}

.clp-banner-success {
  color: #bbf7d0;
  background: rgba(74, 222, 128, 0.1);
  border: 1px solid rgba(74, 222, 128, 0.3);
}

.clp-filters {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
  align-items: center;
}

.clp-input,
.clp-select,
.clp-textarea {
  padding: 10px 16px;
  font-size: 14px;
  font-family: inherit;
  color: #e2e8f0;
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 12px;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.clp-input::placeholder {
  color: #64748b;
}

.clp-input:focus,
.clp-select:focus {
  outline: none;
  border-color: rgba(56, 189, 248, 0.45);
  box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.12);
}

.clp-input-grow {
  flex: 1;
  max-width: 400px;
}

.clp-input-full,
.clp-select-full {
  width: 100%;
  box-sizing: border-box;
}

.clp-select {
  min-width: 140px;
  cursor: pointer;
}

.clp-select option {
  background: #0f172a;
  color: #e2e8f0;
}

.clp-file-input {
  width: 100%;
  font-size: 13px;
  color: #94a3b8;
}

.clp-file-hint {
  margin: 8px 0 0;
  font-size: 13px;
  color: #7dd3fc;
}

.clp-meta {
  margin: 0 0 16px;
  font-size: 14px;
  color: #64748b;
}

.clp-entries {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.clp-entry-card {
  padding: 22px 24px;
  background: rgba(15, 23, 42, 0.58);
  border: 1px solid rgba(148, 163, 184, 0.13);
  border-radius: 20px;
  -webkit-backdrop-filter: blur(16px) saturate(140%);
  backdrop-filter: blur(16px) saturate(140%);
  box-shadow: 0 4px 24px -8px rgba(0, 0, 0, 0.4);
}

.clp-entry-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.clp-doc-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.clp-entry-category {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.12);
  border: 1px solid rgba(56, 189, 248, 0.28);
  border-radius: 999px;
}

.clp-status-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 4px 10px;
  color: #a7f3d0;
  background: rgba(52, 211, 153, 0.12);
  border: 1px solid rgba(52, 211, 153, 0.28);
  border-radius: 999px;
}

.clp-status-badge[data-status='deleted'],
.clp-status-badge[data-status='failed'] {
  color: #fda4af;
  background: rgba(248, 113, 113, 0.12);
  border-color: rgba(248, 113, 113, 0.28);
}

.clp-status-badge[data-status='uploaded'],
.clp-status-badge[data-status='processing'] {
  color: #fde68a;
  background: rgba(251, 191, 36, 0.12);
  border-color: rgba(251, 191, 36, 0.28);
}

.clp-badge-muted {
  color: #94a3b8;
  background: rgba(148, 163, 184, 0.12);
  border-color: rgba(148, 163, 184, 0.25);
}

.clp-doc-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.clp-entry-delete {
  font-size: 12px;
  font-family: inherit;
  color: #fda4af;
  background: none;
  border: none;
  cursor: pointer;
  padding: 8px 12px;
  border-radius: 8px;
  transition: color 0.15s ease, background 0.15s ease;
}

.clp-entry-delete-visible {
  opacity: 1;
}

.clp-entry-delete:hover:not(:disabled) {
  color: #fb7185;
  background: rgba(248, 113, 113, 0.1);
}

.clp-entry-delete:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.clp-entry-question {
  font-size: 16px;
  font-weight: 600;
  color: #f1f5f9;
  margin: 0 0 6px;
}

.clp-doc-filename {
  font-size: 13px;
  color: #64748b;
  margin: 0 0 14px;
  font-family: ui-monospace, monospace;
}

.clp-doc-meta-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 10px 16px;
  margin: 0;
}

.clp-doc-meta-grid dt {
  font-size: 11px;
  color: #64748b;
  margin: 0 0 2px;
}

.clp-doc-meta-grid dd {
  font-size: 13px;
  color: #cbd5e1;
  margin: 0;
}

.clp-btn {
  font-family: inherit;
  cursor: pointer;
  border-radius: 12px;
  padding: 10px 18px;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.clp-btn-sm {
  padding: 8px 14px;
  font-size: 13px;
}

.clp-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.clp-btn-primary {
  color: #e0f2fe;
  background: rgba(56, 189, 248, 0.22);
  border: 1px solid rgba(56, 189, 248, 0.4);
}

.clp-btn-primary:hover:not(:disabled) {
  background: rgba(56, 189, 248, 0.32);
}

.clp-btn-ghost {
  color: #94a3b8;
  background: rgba(148, 163, 184, 0.08);
  border: 1px solid rgba(148, 163, 184, 0.18);
}

.clp-btn-ghost:hover:not(:disabled) {
  color: #cbd5e1;
  background: rgba(148, 163, 184, 0.14);
}

.clp-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(2, 6, 23, 0.72);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 24px;
}

.clp-modal {
  width: 90%;
  max-width: 600px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.98) 0%, rgba(8, 18, 43, 0.98) 100%);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 24px;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55);
}

.clp-modal-wide {
  max-width: 900px;
}

.clp-modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 24px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  flex-shrink: 0;
}

.clp-modal-title {
  font-size: 18px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0;
}

.clp-modal-close {
  font-size: 24px;
  line-height: 1;
  color: #94a3b8;
  background: none;
  border: none;
  cursor: pointer;
}

.clp-modal-body {
  padding: 24px;
  overflow-y: auto;
}

.clp-detail-body {
  max-height: calc(90vh - 140px);
}

.clp-form-group {
  margin-bottom: 18px;
}

.clp-form-label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  color: #94a3b8;
  margin-bottom: 8px;
}

.clp-modal-foot {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
  flex-shrink: 0;
}

.clp-detail-meta {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
  margin: 0 0 20px;
}

.clp-detail-meta dt {
  font-size: 11px;
  color: #64748b;
  margin: 0 0 4px;
}

.clp-detail-meta dd {
  font-size: 14px;
  color: #e2e8f0;
  margin: 0;
}

.clp-detail-section-title {
  font-size: 14px;
  font-weight: 600;
  color: #94a3b8;
  margin: 0 0 10px;
}

.clp-content-preview {
  margin: 0 0 24px;
  padding: 16px;
  max-height: 200px;
  overflow: auto;
  font-size: 13px;
  line-height: 1.6;
  color: #cbd5e1;
  white-space: pre-wrap;
  word-break: break-word;
  background: rgba(2, 6, 23, 0.5);
  border: 1px solid rgba(148, 163, 184, 0.12);
  border-radius: 12px;
  font-family: inherit;
}

.clp-chunks {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.clp-chunk-card {
  padding: 14px 16px;
  background: rgba(15, 23, 42, 0.6);
  border: 1px solid rgba(148, 163, 184, 0.12);
  border-radius: 14px;
}

.clp-chunk-head {
  display: flex;
  gap: 12px;
  margin-bottom: 8px;
  font-size: 12px;
  font-weight: 600;
  color: #7dd3fc;
}

.clp-chunk-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.55;
  color: #94a3b8;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
}

.clp-page :deep(.empty-state) {
  padding: 48px 24px;
  background: rgba(15, 23, 42, 0.45);
  border: 1px solid rgba(148, 163, 184, 0.1);
  border-radius: 24px;
}

.coach-loading-soft {
  min-height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: rgba(203, 213, 225, 0.62);
  font-size: 14px;
}

@media (max-width: 1024px) {
  .clp-inner {
    width: min(1320px, calc(100% - 48px));
  }

  .clp-page-header {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
