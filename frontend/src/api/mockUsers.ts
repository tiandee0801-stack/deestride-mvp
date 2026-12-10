/** MVP 前端 mock 学员账号存储（localStorage），不用于生产 */

export const MOCK_USERS_STORAGE_KEY = 'ankle_training_mock_users'

export interface MockStoredUser {
  id: number
  username: string
  password: string
  nickname?: string
  createdAt: string
  updatedAt: string
}

const DEFAULT_MOCK_USERS: MockStoredUser[] = [
  {
    id: 1,
    username: 'ami',
    password: '123456',
    nickname: 'ami',
    createdAt: '2026-01-01T00:00:00.000Z',
    updatedAt: '2026-01-01T00:00:00.000Z'
  },
  {
    id: 2,
    username: 'test',
    password: '123456',
    nickname: '测试用户',
    createdAt: '2026-01-01T00:00:00.000Z',
    updatedAt: '2026-01-01T00:00:00.000Z'
  },
  {
    id: 3,
    username: 'demo',
    password: '123456',
    nickname: 'demo',
    createdAt: '2026-01-01T00:00:00.000Z',
    updatedAt: '2026-01-01T00:00:00.000Z'
  },
  {
    id: 4,
    username: '小明',
    password: '123456',
    nickname: '小明',
    createdAt: '2026-01-01T00:00:00.000Z',
    updatedAt: '2026-01-01T00:00:00.000Z'
  }
]

function nowIso(): string {
  return new Date().toISOString()
}

function normalizeUsername(username: string): string {
  return username.trim()
}

export function loadMockUsers(): MockStoredUser[] {
  initMockUsersIfNeeded()
  try {
    const raw = localStorage.getItem(MOCK_USERS_STORAGE_KEY)
    if (!raw) return [...DEFAULT_MOCK_USERS]
    const parsed = JSON.parse(raw) as MockStoredUser[]
    return Array.isArray(parsed) ? parsed : [...DEFAULT_MOCK_USERS]
  } catch {
    return [...DEFAULT_MOCK_USERS]
  }
}

function persistMockUsers(users: MockStoredUser[]): void {
  localStorage.setItem(MOCK_USERS_STORAGE_KEY, JSON.stringify(users))
}

/** localStorage 无数据时写入默认学员账号 */
export function initMockUsersIfNeeded(): void {
  if (localStorage.getItem(MOCK_USERS_STORAGE_KEY)) return
  persistMockUsers(DEFAULT_MOCK_USERS.map(u => ({ ...u })))
}

export function findMockUser(username: string): MockStoredUser | undefined {
  const key = normalizeUsername(username)
  if (!key) return undefined
  return loadMockUsers().find(u => u.username === key)
}

export function addMockUser(
  username: string,
  password: string,
  nickname?: string
): MockStoredUser {
  const name = normalizeUsername(username)
  if (!name) {
    throw new Error('用户名不能为空')
  }
  const users = loadMockUsers()
  if (users.some(u => u.username === name)) {
    throw new Error('用户名已存在')
  }
  const nextId = users.reduce((max, u) => Math.max(max, u.id), 0) + 1
  const ts = nowIso()
  const created: MockStoredUser = {
    id: nextId,
    username: name,
    password,
    nickname: nickname?.trim() || name,
    createdAt: ts,
    updatedAt: ts
  }
  persistMockUsers([...users, created])
  return created
}

export function updateMockUserPassword(
  username: string,
  currentPassword: string,
  newPassword: string
): void {
  const name = normalizeUsername(username)
  if (!name) {
    throw new Error('当前用户不存在，请重新登录')
  }
  const users = loadMockUsers()
  const index = users.findIndex(u => u.username === name)
  if (index === -1) {
    throw new Error('当前用户不存在，请重新登录')
  }
  const user = users[index]
  if (user.password !== currentPassword) {
    throw new Error('当前密码不正确')
  }
  if (newPassword.length < 6) {
    throw new Error('新密码至少 6 位')
  }
  const updated: MockStoredUser = {
    ...user,
    password: newPassword,
    updatedAt: nowIso()
  }
  const next = [...users]
  next[index] = updated
  persistMockUsers(next)
}
