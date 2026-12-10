import api from './index'
import type { AskHistoryItem, AskRequest, AskResponse } from './types'

/** Ask may wait for LLM generation; use a longer timeout than the default 10s. */
const ASK_TIMEOUT_MS = 60000

export function askQuestion(payload: AskRequest): Promise<AskResponse> {
  return api.post('/ask', payload, { timeout: ASK_TIMEOUT_MS })
}

export function getAskHistory(params: {
  user_id: number
  limit?: number
  conversation_id?: number
}): Promise<AskHistoryItem[]> {
  return api.get('/ask/history', { params })
}

export interface AskTrainingContext {
  id: number
  title: string
}

export function getAskTrainingContext(taskId: number, signal?: AbortSignal): Promise<AskTrainingContext> {
  return api.get(`/ask/training-context/${taskId}`, { signal })
}
