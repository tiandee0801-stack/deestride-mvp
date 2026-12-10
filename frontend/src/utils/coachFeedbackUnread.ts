type CoachReplyTimeRow = {
  created_at?: string
  createdAt?: string
}

function replyCreatedAt(row: CoachReplyTimeRow): string | null {
  const raw = row.created_at ?? row.createdAt
  if (raw == null || raw === '') return null
  return String(raw)
}

export function coachFeedbackLastSeenKey(userId: number): string {
  return `coachFeedbackLastSeen:${userId}`
}

export function readLastSeenCoachFeedbackAt(userId: number): string | null {
  try {
    return localStorage.getItem(coachFeedbackLastSeenKey(userId))
  } catch {
    return null
  }
}

export function writeLastSeenCoachFeedbackAt(userId: number, iso: string): void {
  try {
    localStorage.setItem(coachFeedbackLastSeenKey(userId), iso)
  } catch {
    // ignore storage failures
  }
}

export function maxCoachFeedbackCreatedAt(rows: CoachReplyTimeRow[]): string | null {
  let latest: string | null = null
  let latestTime = Number.NEGATIVE_INFINITY

  for (const row of rows) {
    const raw = replyCreatedAt(row)
    if (!raw) continue
    const time = new Date(raw).getTime()
    if (!Number.isFinite(time)) continue
    if (time > latestTime) {
      latestTime = time
      latest = raw
    }
  }

  return latest
}

export function countUnreadCoachFeedback(
  rows: CoachReplyTimeRow[],
  userId: number
): number {
  if (!rows.length) return 0

  const lastSeen = readLastSeenCoachFeedbackAt(userId)
  if (!lastSeen) return rows.length

  const seenTime = new Date(lastSeen).getTime()
  if (!Number.isFinite(seenTime)) return rows.length

  let count = 0
  for (const row of rows) {
    const raw = replyCreatedAt(row)
    if (!raw) continue
    const time = new Date(raw).getTime()
    if (Number.isFinite(time) && time > seenTime) count++
  }
  return count
}

export function markCoachFeedbackAsRead(
  userId: number,
  rows: CoachReplyTimeRow[]
): void {
  const latest = maxCoachFeedbackCreatedAt(rows)
  writeLastSeenCoachFeedbackAt(userId, latest ?? new Date().toISOString())
}

export function formatCoachFeedbackUnreadBadge(count: number): string {
  if (count <= 0) return ''
  if (count > 9) return '9+'
  return String(count)
}
