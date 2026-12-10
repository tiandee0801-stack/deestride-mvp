import api from './index'
import type {
  LearnerContextSummary,
  RetrievalLogListItem,
  RetrievalLogListParams
} from './types'

export function getAdminStats(): Promise<any> {
  return api.get('/admin/stats/overview')
}

export function getAdminUsers(params?: any): Promise<any> {
  return api.get('/admin/users/', { params })
}

export function getAdminUserDetail(userId: number | string): Promise<any> {
  return api.get(`/admin/users/${userId}`)
}

export function getAdminTrainingLogs(params?: any): Promise<any> {
  return api.get('/admin/training-logs/', { params })
}

export function getAdminTrainingLogDetail(logId: number | string): Promise<any> {
  return api.get(`/admin/training-logs/${logId}`)
}

export function getRiskTickets(params?: any): Promise<any> {
  return api.get('/admin/risk-tickets/', { params })
}

export function getRiskTicket(ticketId: number | string): Promise<any> {
  return api.get(`/admin/risk-tickets/${ticketId}`)
}

export function createRiskTicket(data: any): Promise<any> {
  return api.post('/admin/risk-tickets/', data)
}

export function updateRiskTicket(ticketId: number | string, data: any): Promise<any> {
  return api.put(`/admin/risk-tickets/${ticketId}`, data)
}

export function getAdminCoachReplies(params?: any): Promise<any> {
  return api.get('/admin/coach-replies/', { params })
}

export function createAdminCoachReply(data: any): Promise<any> {
  return api.post('/admin/coach-replies/', data)
}

export function getRetrievalLogs(
  params?: RetrievalLogListParams
): Promise<RetrievalLogListItem[]> {
  return api.get('/admin/retrieval-logs/', { params })
}

export function getUserContextSummary(
  userId: number | string
): Promise<LearnerContextSummary> {
  return api.get(`/admin/users/${userId}/context-summary`)
}
