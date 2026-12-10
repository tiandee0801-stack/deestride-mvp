import type { RiskTicketStatus, RiskTicketSubmission } from './riskTickets'

export interface User {
  id: number
  username: string
  nickname?: string
  phone?: string | null
  role: 'user' | 'student' | 'coach' | 'admin'
  currentStage?: 'protect' | 'recover' | 'strengthen' | 'return'
}

export interface BackendUser {
  id: number
  nickname?: string | null
  username?: string | null
  phone?: string | null
  role: User['role']
  current_stage?: string | null
}

export interface UserRegisterPayload {
  nickname: string
  phone?: string
  password: string
}

export interface UserStatus {
  user_id: number
  today_checked_in: boolean
  current_stage: string
  consecutive_days: number
  latest_pain_score?: number | null
  latest_checkin_date?: string | null
  has_assessment: boolean
  total_checkins?: number
  total_training_logs?: number
}

export interface LoginRequest {
  username: string
  password: string
}

export interface LoginResponse {
  id: number
  username: string
  role: string
  token: string
}

export interface RegisterRequest {
  username: string
  password: string
  phone?: string
}

export interface Assessment {
  id: number
  userId: number
  injuryDate: string
  injuryCause: string
  painScore: number
  hasSwelling: boolean
  walkPain: boolean
  canJog: boolean
  canSingleStand: boolean
  canSingleHeel: boolean
  canJump: boolean
  hasInstability: boolean
  hasSeenDoctor: boolean
  doctorRestricted: boolean
  targetSport: string
  mainConcern: string
  suggestedStage: 'protect' | 'recover' | 'strengthen' | 'return'
  riskLevel: 'high' | 'medium' | 'low'
  createdAt: string
}

export interface Checkin {
  id: number
  userId: number
  checkinDate: string
  checkin_date?: string
  stage: 'protect' | 'recover' | 'strengthen' | 'return'
  painScore: number
  swellingStatus?: 'none' | 'reduced' | 'increased'
  note?: string
  riskLevel: 'high' | 'medium' | 'low'
  createdAt: string
}

export interface CheckinCreatePayload {
  user_id: number
  training_day?: number
  pain_score?: number
  mood?: string
  note?: string
  checkin_date?: string
}

export interface TrainingLog {
  id: number
  userId: number
  logDate: string
  stage: 'protect' | 'recover' | 'strengthen' | 'return'
  completion_status?: 'completed' | 'partial' | 'incomplete'
  content: string
  completionStatus: 'completed' | 'partial' | 'incomplete'
  painScore: number
  swellingChange: 'none' | 'reduced' | 'increased'
  instabilityStatus: 'none' | 'slight' | 'obvious'
  fatigueLever: number
  note?: string
  needCoachReview: boolean
  riskLevel: 'high' | 'medium' | 'low'
  videoId?: number
  createdAt: string
}

export type SwellingChange = TrainingLog['swellingChange']
export type InstabilityStatus = TrainingLog['instabilityStatus']

export function parseSwellingChangeFromRow(
  row: Record<string, unknown>
): SwellingChange {
  const value = String(row.swelling_change ?? row.swellingChange ?? 'none')
  if (value === 'none' || value === 'reduced' || value === 'increased') {
    return value
  }
  return 'none'
}

export function parseInstabilityStatusFromRow(
  row: Record<string, unknown>
): InstabilityStatus {
  const value = String(row.instability_status ?? row.instabilityStatus ?? 'none')
  if (value === 'none' || value === 'slight' || value === 'obvious') {
    return value
  }
  return 'none'
}

export interface TrainingLogCreatePayload {
  user_id: number
  title?: string
  content?: string
  media_url?: string
  pain_before?: number
  pain_after?: number
  swelling_change?: SwellingChange
  instability_status?: InstabilityStatus
  completion_status?: 'completed' | 'partial' | 'incomplete'
  stage?: 'protect' | 'recover' | 'strengthen' | 'return'
}

export interface Ticket {
  id: number
  userId: number
  title: string
  description?: string
  triggerType: 'assessment' | 'checkin' | 'training_log' | 'message' | 'manual'
  triggerId?: number
  triggerSnapshot?: string
  status: 'pending' | 'processing' | 'replied' | 'closed'
  riskLevel: 'high' | 'medium' | 'low'
  createdAt: string
  updatedAt: string
  closedAt?: string
}

export interface TicketReply {
  id: number
  ticketId: number
  coachId: number
  coachName: string
  content: string
  createdAt: string
}

export interface Message {
  id: number
  conversationId: number
  role: 'user' | 'assistant'
  content: string
  intentType?: string
  riskLevel?: 'high' | 'medium' | 'low'
  sourceType?: 'qa_match' | 'rag' | 'generated'
  ticketCreated?: boolean
  createdAt: string
}

export interface Conversation {
  id: number
  userId: number
  title?: string
  createdAt: string
  updatedAt: string
}

/** Legacy mock shape used by mock.ts only; not the backend knowledge API. */
export interface KnowledgeDoc {
  id: number
  title: string
  filePath: string
  qaCount: number
  chunkCount: number
  uploaderId: number
  uploaderName: string
  createdAt: string
}

/** Backend knowledge document lifecycle status (uploaded is transient during ingest). */
export type KnowledgeDocStatus =
  | 'indexed'
  | 'uploaded'
  | 'processing'
  | 'failed'
  | 'deleted'

/** Backend GET /api/knowledge/docs query params (snake_case). */
export interface KnowledgeListParams {
  status?: KnowledgeDocStatus | string
  doc_type?: string
  include_deleted?: boolean
  limit?: number
  offset?: number
}

/** Backend knowledge document list item (snake_case). */
export interface KnowledgeDocListItem {
  id: number
  title: string
  filename: string
  doc_type: string
  status: KnowledgeDocStatus | string
  version: number
  created_by: string | null
  enabled: boolean
  created_at: string
  updated_at: string
  chunk_count: number
}

export interface KnowledgeDocListResponse {
  items: KnowledgeDocListItem[]
  total: number
  limit: number
  offset: number
}

export interface KnowledgeDocChunk {
  id: number
  chunk_index: number
  section_title: string | null
  chunk_text: string
  keywords: string | null
  metadata_json: string | null
  created_at: string
  updated_at: string
}

/** Backend GET /api/knowledge/docs/{doc_id} (snake_case). */
export interface KnowledgeDocDetail {
  id: number
  title: string
  filename: string
  content: string | null
  doc_type: string
  status: KnowledgeDocStatus | string
  version: number
  created_by: string | null
  enabled: boolean
  created_at: string
  updated_at: string
  chunk_count: number
  chunks: KnowledgeDocChunk[]
}

export interface KnowledgeUploadResponse {
  doc_id: number
  title: string
  filename: string
  doc_type: string
  status: string
  chunk_count: number
}

export interface KnowledgeDocStatusResponse {
  doc_id: number
  status: string
  chunk_count: number
}

export interface KnowledgeUploadParams {
  file: File
  title?: string
  doc_type?: string
  created_by?: string
}

export interface CoachNote {
  id: number
  coachId: number
  userId: number
  targetType: 'user' | 'assessment' | 'checkin' | 'training_log' | 'video' | 'ticket'
  targetId: number
  noteType: 'observation' | 'suggestion' | 'warning' | 'stage_advice'
  content: string
  isVisibleToUser: boolean
  createdAt: string
}

export interface Video {
  id: number
  userId: number
  linkedType: 'checkin' | 'training_log'
  linkedId: number
  fileName: string
  filePath: string
  fileSize: number
  sourceType?: 'checkin' | 'training_log'
  createdAt: string
}

export interface DashboardData {
  highRiskUsers: { userId: number; username: string; openTicketCount: number }[]
  pendingTickets: { id: number; userName: string; title: string; riskLevel: string; createdAt: string }[]
  needReviewLogs: { id: number; userName: string; logDate: string; painScore: number }[]
  painIncreasedUsers: { userId: number; username: string; avgPainRecent: number; avgPainBefore: number }[]
  inactiveUsers: { userId: number; username: string; lastCheckinDate: string; daysInactive: number }[]
  recentVideos: { id: number; userName: string; uploadTime: string }[]
  stats: { totalUsers: number; active7d: number; pendingTicketCount: number }
}

export interface UserStats {
  totalCheckins: number
  consecutiveCheckins: number
  totalLogs: number
  latestPainScore?: number
  stageProgress?: {
    stage: string
    days: number
  }
}

/** POST /api/ask */
export interface AskReference {
  title: string
  locator?: string | null
  pdf_page_start?: number | null
  pdf_page_end?: number | null
  doi?: string | null
  url?: string | null
}

export interface AskSource {
  doc_id: number
  chunk_id: number
  title: string
  section_title?: string | null
  score: number
  references?: AskReference[]
}

export interface AskRequest {
  query: string
  user_id?: number
  conversation_id?: number
  training_task_id?: number
}

export interface AskHistoryItem {
  id: number
  query: string
  answer: string
  final_answer_type?: string | null
  retrieval_method?: string | null
  risk_level?: string | null
  ticket_id?: number | null
  ticket_status?: RiskTicketStatus | null
  ticket_submission?: RiskTicketSubmission | null
  sources?: AskSource[]
  guidance_references?: AskReference[]
  training_task_id?: number | null
  created_at: string
}

export interface AskResponse {
  answer: string
  final_answer_type: string
  retrieval_method: string
  risk_level?: string | null
  matched_qa_id?: number | null
  matched_chunk_ids?: number[]
  similarity_score?: number | null
  ticket_id?: number | null
  ticket_status?: RiskTicketStatus | null
  ticket_submission?: RiskTicketSubmission | null
  sources?: AskSource[]
  guidance_references?: AskReference[]
  log_id?: number | null
  training_task_id?: number | null
}

export type RetrievalLogSourceType = 'faq' | 'knowledge' | 'risk_rule' | 'unknown'

export interface RetrievalLogSourceSummary {
  type: RetrievalLogSourceType
  title: string
  section?: string | null
}

export interface RetrievalLogListItem {
  id: number
  user_id?: number | null
  user_nickname?: string | null
  query: string
  answer_summary: string
  final_answer_type?: string | null
  retrieval_method?: string | null
  intent?: string | null
  risk_level?: string | null
  similarity_score?: number | null
  created_at: string
  has_ticket: boolean
  ticket_status?: string | null
  source_summaries: RetrievalLogSourceSummary[]
}

export interface RetrievalLogListParams {
  user_id?: number
  final_answer_type?: string
  retrieval_method?: string
  risk_level?: string
  intent?: string
  limit?: number
  offset?: number
}

export interface LearnerContextUser {
  nickname: string
  current_stage?: string | null
  training_day: number
}

export interface LearnerContextCheckin {
  pain_score?: number | null
  mood?: string | null
  note?: string | null
  risk_level?: string | null
  training_day?: number | null
  checkin_date?: string | null
}

export interface LearnerContextTrainingLog {
  title: string
  pain_before?: number | null
  pain_after?: number | null
  swelling_change?: string | null
  instability_status?: string | null
  completion_status?: string | null
  stage?: string | null
  content?: string | null
  created_at?: string | null
}

export interface LearnerContextAssessment {
  assessment_type: string
  score?: number | null
  result_summary?: string | null
  risk_flag: boolean
  created_at?: string | null
}

export interface LearnerContextCoachReply {
  content: string
  coach_name: string
  related_type: string
  created_at?: string | null
}

export interface LearnerContextTrainingContent {
  title: string
  stage?: string | null
  content?: string | null
}

export interface LearnerContextSummary {
  user: LearnerContextUser
  latest_checkin?: LearnerContextCheckin | null
  latest_training_log?: LearnerContextTrainingLog | null
  latest_assessment?: LearnerContextAssessment | null
  latest_coach_reply?: LearnerContextCoachReply | null
  stage_training_content: LearnerContextTrainingContent[]
  today_plan_available: boolean
  today_plan_summary: string
  missing_fields: string[]
  coach_summary: string[]
  risk_signal_summary: string
}
