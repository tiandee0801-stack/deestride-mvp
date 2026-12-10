export type TicketUiStatus = 'pending' | 'processing' | 'replied' | 'closed'

/** Map backend risk ticket status to coach UI status. */
export function mapTicketUiStatus(status: string): TicketUiStatus {
  const s = status.trim().toLowerCase()
  if (s === 'closed') return 'closed'
  if (s === 'replied' || s === 'resolved') return 'replied'
  if (s === 'processing' || s === 'in_progress') return 'processing'
  if (s === 'open' || s === 'pending') return 'pending'
  return 'pending'
}

export function matchesTicketStatusFilter(
  ticketStatus: TicketUiStatus,
  filter: string
): boolean {
  if (filter === 'all') return true
  if (filter === 'pending') return ticketStatus === 'pending'
  if (filter === 'replied') return ticketStatus === 'replied'
  if (filter === 'closed') return ticketStatus === 'closed'
  if (filter === 'processing') return ticketStatus === 'processing'
  return ticketStatus === filter
}

export function isTicketActionable(ticketStatus: TicketUiStatus): boolean {
  return ticketStatus !== 'closed'
}

/** Strict pending / open tickets only (excludes replied and closed). */
export function countPendingTickets(
  tickets: { status: TicketUiStatus }[]
): number {
  return tickets.filter((t) => t.status === 'pending').length
}

export function isPendingTicketRow(status: string): boolean {
  return mapTicketUiStatus(status) === 'pending'
}
