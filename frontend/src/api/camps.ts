import api from './index'

export type UpgradeCamp = 'rebuild' | 'return_to_sport'
export type Camp = 'foundation' | UpgradeCamp
export type CampDecision = 'grant' | 'decline' | 'revoke'
export type CampState = 'locked' | 'available' | 'requested' | 'passed' | 'active' | 'revoked' | 'declined'

export interface CampAccess {
  learner_id: number
  dossier: {
    training_clearance: boolean | null
    restrictions: string | null
    goal: string | null
    submitted_at: string | null
  } | null
  camps: { camp: Camp; state: CampState; updated_at: string | null }[]
  history: { camp: Camp; action: string; reason: string | null; created_at: string }[]
}

interface Screening {
  training_clearance: boolean
  restrictions?: string
  goal?: string
}

export function getCampAccess(learnerId?: number): Promise<CampAccess> {
  return api.get(learnerId == null ? '/camps/me' : `/camps/learners/${learnerId}`)
}

export function submitScreening(data: Screening): Promise<CampAccess> {
  return api.put('/camps/me/screening', data)
}

export function applyForCamp(camp: UpgradeCamp): Promise<CampAccess> {
  return api.post(`/camps/me/${camp}/applications`)
}

export function decideCampAccess(
  learnerId: number,
  camp: Camp,
  data: { decision: CampDecision; reason: string; attest_screening?: boolean }
): Promise<CampAccess> {
  return api.post(`/camps/learners/${learnerId}/${camp}/decisions`, data)
}
