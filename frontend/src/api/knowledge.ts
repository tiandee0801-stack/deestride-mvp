import api from './index'
import type {
  KnowledgeDocDetail,
  KnowledgeDocListResponse,
  KnowledgeDocStatusResponse,
  KnowledgeListParams,
  KnowledgeUploadParams,
  KnowledgeUploadResponse,
} from './types'

const BASE = '/knowledge'

/** Map UI status filter to GET /api/knowledge/docs query params. */
export function buildKnowledgeListParams(filters: {
  status?: string
  doc_type?: string
  limit?: number
  offset?: number
}): KnowledgeListParams {
  const params: KnowledgeListParams = {
    limit: filters.limit ?? 50,
    offset: filters.offset ?? 0,
  }

  const status = filters.status?.trim()
  if (status === 'deleted') {
    params.include_deleted = true
    params.status = 'deleted'
  } else if (status && status !== 'all') {
    params.status = status
    params.include_deleted = false
  } else {
    params.include_deleted = false
  }

  const docType = filters.doc_type?.trim()
  if (docType && docType !== 'all') {
    params.doc_type = docType
  }

  return params
}

export function listKnowledgeDocs(
  params?: KnowledgeListParams,
): Promise<KnowledgeDocListResponse> {
  return api.get(`${BASE}/docs`, { params })
}

export function getKnowledgeDoc(docId: number): Promise<KnowledgeDocDetail> {
  return api.get(`${BASE}/docs/${docId}`)
}

export async function uploadKnowledgeDoc(
  params: KnowledgeUploadParams,
): Promise<KnowledgeUploadResponse> {
  const formData = new FormData()
  formData.append('file', params.file)
  if (params.title?.trim()) {
    formData.append('title', params.title.trim())
  }
  if (params.doc_type?.trim()) {
    formData.append('doc_type', params.doc_type.trim())
  }
  if (params.created_by?.trim()) {
    formData.append('created_by', params.created_by.trim())
  }

  return api.post(`${BASE}/upload`, formData, { timeout: 60000 })
}

export function deleteKnowledgeDoc(docId: number): Promise<KnowledgeDocStatusResponse> {
  return api.delete(`${BASE}/docs/${docId}`)
}

export function reindexKnowledgeDoc(docId: number): Promise<KnowledgeDocStatusResponse> {
  return api.post(`${BASE}/docs/${docId}/reindex`)
}

export function restoreKnowledgeDoc(docId: number): Promise<KnowledgeDocStatusResponse> {
  return api.post(`${BASE}/docs/${docId}/restore`)
}
