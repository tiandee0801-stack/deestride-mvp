import api from './index'
import type { Camp } from './camps'

export type FeedbackPhase = 'T0' | 'T1' | 'T2' | 'T3'
export type StageDecision = 'PASS' | 'HOLD' | 'REGRESS' | 'STOP'
export type ReportDecision = StageDecision | 'completed' | 'needs_follow_up'

export interface DeliveryLesson {
  id: number
  camp: Camp
  title: string
  body: string
  version: number
  completed_at: string | null
}

export interface DeliveryFeedback {
  phase: FeedbackPhase
  occurred_at: string
  submitted_at: string
  notes: string
  revision: number
}

export interface DeliveryReport {
  version: number
  decision: ReportDecision
  summary: string
  created_at: string
  is_current: boolean
  feedback: DeliveryFeedback[]
}

export interface DeliveryTask {
  id: number
  lesson_id: number | null
  lesson_title: string | null
  lesson_version: number | null
  camp: Camp
  title: string
  instructions: string
  assigned_at: string
  can_submit: boolean
  can_review: boolean
  allows_limited_calf: boolean
  feedback: DeliveryFeedback[]
  reports: DeliveryReport[]
}

export interface DeliveryWorkspace {
  learner_id: number
  lessons: DeliveryLesson[]
  can_assign_task: boolean
  can_assign_personal_task: boolean
  tasks: DeliveryTask[]
}

export interface FeedbackInput {
  occurred_at: string
  notes: string
}

export interface ReportInput {
  decision: StageDecision
  summary: string
}

export function getDelivery(learnerId?: number): Promise<DeliveryWorkspace> {
  return api.get(learnerId === undefined ? '/delivery/me' : `/delivery/learners/${learnerId}`)
}

export function completeLesson(lessonId: number): Promise<DeliveryWorkspace> {
  return api.put(`/delivery/me/lessons/${lessonId}/completion`)
}

export function saveDeliveryFeedback(
  taskId: number,
  phase: FeedbackPhase,
  data: FeedbackInput
): Promise<DeliveryWorkspace> {
  return api.put(`/delivery/me/tasks/${taskId}/feedback/${phase}`, data)
}

export function assignDeliveryTask(
  learnerId: number,
  data: { lesson_id: number | null; title: string; instructions: string; request_id?: string }
): Promise<DeliveryWorkspace> {
  return api.post(`/delivery/learners/${learnerId}/tasks`, data)
}

export function recordDeliveryReport(
  learnerId: number,
  taskId: number,
  data: ReportInput
): Promise<DeliveryWorkspace> {
  return api.post(`/delivery/learners/${learnerId}/tasks/${taskId}/reports`, data)
}
