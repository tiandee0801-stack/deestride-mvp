import api from './index'

export type RiskTicketStatus = 'open' | 'processing' | 'replied' | 'closed'
export type RiskTicketSubmission = 'not_requested' | 'created' | 'failed' | 'not_recorded'

export interface RiskTicketSummary {
  id: number
  source_type: string
  title: string
  status: RiskTicketStatus
  risk_level: string
  created_at: string
  updated_at: string
}

export interface RiskTicketReply {
  id: number
  content: string
  coach_name: string
  created_at: string
}

export interface RiskTicketDetail extends RiskTicketSummary {
  description: string | null
  replies: RiskTicketReply[]
}

export interface CoachRiskTicketDetail extends RiskTicketDetail {
  user_id: number
  source_id: number
  display_user_name?: string | null
  user_nickname?: string | null
}

export function getOwnRiskTickets(): Promise<RiskTicketSummary[]> {
  return api.get('/coach/replies/tickets')
}

export function getOwnRiskTicket(ticketId: number): Promise<RiskTicketDetail> {
  return api.get(`/coach/replies/tickets/${ticketId}`)
}

export function getCoachRiskTicket(ticketId: number): Promise<CoachRiskTicketDetail> {
  return api.get(`/admin/risk-tickets/${ticketId}`)
}

export function decideCoachRiskTicket(
  ticketId: number,
  decision: { action: 'reply'; content: string } | { action: 'close' }
): Promise<CoachRiskTicketDetail> {
  return api.post(`/admin/risk-tickets/${ticketId}/decision`, decision)
}

export interface CoachReviewReceipt {
  ticket_id: number
  status: RiskTicketStatus
  created: boolean
}

export function requestCoachReview(data: {
  log_id: number
  training_task_id?: number
}): Promise<CoachReviewReceipt> {
  return api.post('/coach/replies/review-requests', data)
}
