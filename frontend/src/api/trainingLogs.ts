import api from './index'
import type { TrainingLogCreatePayload } from './types'

export function normalizeTrainingLogList(raw: unknown): Record<string, unknown>[] {
  if (Array.isArray(raw)) return raw as Record<string, unknown>[]
  if (raw && typeof raw === 'object') {
    const payload = raw as Record<string, unknown>
    if (Array.isArray(payload.items)) return payload.items as Record<string, unknown>[]
    if (Array.isArray(payload.data)) return payload.data as Record<string, unknown>[]
  }
  return []
}

export function getTrainingLogs(params?: { user_id: number }): Promise<unknown> {
  return api.get('/training-logs/', { params })
}

export function createTrainingLog(data: TrainingLogCreatePayload): Promise<any> {
  return api.post('/training-logs/', data)
}
