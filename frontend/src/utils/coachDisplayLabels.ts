const ASSESSMENT_TYPE_LABELS: Record<string, string> = {
  ankle_full_v1: '完整脚踝自测',
  ankle_basic_v1: '基础脚踝自测'
}

const RELATED_TYPE_LABELS: Record<string, string> = {
  risk_ticket: '风险工单',
  training_log: '训练日志',
  ai_ask: 'AI助手',
  ask: 'AI助手',
  chat: 'AI助手',
  message: 'AI助手',
  assessment: '自测建档',
  checkin: '打卡记录',
  manual: '相关记录'
}

export function formatAssessmentType(raw: unknown): string {
  const value = String(raw ?? '').trim()
  if (!value) return '自测记录'
  return ASSESSMENT_TYPE_LABELS[value] ?? '自测记录'
}

export function formatRelatedType(raw: unknown): string {
  const value = String(raw ?? '').trim().toLowerCase()
  if (!value) return '相关记录'
  return RELATED_TYPE_LABELS[value] ?? '相关记录'
}
