export function mapBackendStageToKey(stage?: string | null): StageKey | null {
  const text = (stage || '').trim()
  if (!text || text === '待评估' || text === '未建档') return null
  if (text === 'protect' || text === 'recover' || text === 'strengthen' || text === 'return') {
    return text
  }
  if (text.includes('保护')) return 'protect'
  if (text.includes('强化') || text.includes('力量')) return 'strengthen'
  if (text.includes('重返') || text.includes('回归') || text.includes('返场')) return 'return'
  if (text.includes('恢复') || text.includes('基础')) return 'recover'
  return 'recover'
}

export type StageKey = 'protect' | 'recover' | 'strengthen' | 'return'

export function formatDisplayStage(stage?: string | null): string {
  const text = (stage || '').trim()
  if (!text || text === '待评估' || text === '未建档') return '待评估'
  if (text === 'protect') return '保护期'
  if (text === 'recover') return '恢复期'
  if (text === 'strengthen') return '强化期'
  if (text === 'return') return '重返期'
  return text
}
