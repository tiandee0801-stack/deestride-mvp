import type { BackendUser, User } from '@/api/types'

export function mapBackendUserToStore(row: BackendUser): User {
  const stageRaw =
    row.current_stage != null ? String(row.current_stage) : undefined
  return {
    id: Number(row.id),
    username: String(row.nickname ?? row.username ?? ''),
    nickname: row.nickname != null ? String(row.nickname) : undefined,
    phone: row.phone != null ? String(row.phone) : null,
    role: row.role,
    currentStage: mapStageToStore(stageRaw)
  }
}

function mapStageToStore(
  stage?: string
): User['currentStage'] | undefined {
  if (!stage) return undefined
  if (stage === '待评估' || stage === '未建档') return undefined
  if (stage === 'protect' || stage === 'recover' || stage === 'strengthen' || stage === 'return') {
    return stage
  }
  if (stage.includes('保护')) return 'protect'
  if (stage.includes('强化') || stage.includes('力量')) return 'strengthen'
  if (stage.includes('重返') || stage.includes('回归') || stage.includes('返场')) return 'return'
  if (stage.includes('恢复') || stage.includes('基础')) return 'recover'
  return 'recover'
}

export function getOptionalUserId(user: User | null | undefined): number | undefined {
  if (!user) return undefined
  const raw =
    (user as { id?: unknown; userId?: unknown }).id ??
    (user as { userId?: unknown }).userId
  if (raw == null || raw === '') return undefined
  const id = typeof raw === 'number' ? raw : Number(raw)
  if (Number.isFinite(id) && id > 0) return id
  return undefined
}

export function resolveLearnerDisplayName(
  row: Record<string, unknown>,
  fallbackUserId?: number
): string {
  const display = row.display_user_name ?? row.displayUserName
  if (display != null && String(display).trim()) {
    return String(display).trim()
  }
  const nickname = row.user_nickname ?? row.userNickname
  if (nickname != null && String(nickname).trim()) {
    return String(nickname).trim()
  }
  const phone = row.user_phone ?? row.userPhone
  if (phone != null && String(phone).trim()) {
    return String(phone).trim()
  }
  const userId = Number(row.user_id ?? row.userId ?? fallbackUserId ?? 0)
  if (userId > 0) return `学员 #${userId}`
  return '匿名用户'
}

export function requireUserId(
  user: User | null | undefined,
  message = '请先登录'
): number {
  const id = getOptionalUserId(user)
  if (id == null) {
    throw new Error(message)
  }
  return id
}
