// Mock data for development before backend is ready

import type {
  User,
  Assessment,
  Checkin,
  TrainingLog,
  Ticket,
  Message,
  Conversation,
  KnowledgeDoc,
  DashboardData,
  UserStats
} from './types'
import {
  findMockUser,
  addMockUser,
  updateMockUserPassword,
  initMockUsersIfNeeded
} from './mockUsers'

// Simulated delay
const delay = (ms: number) => new Promise(resolve => setTimeout(resolve, ms))

// Return today's date as YYYY-MM-DD in local timezone (not UTC)
function localDateStr(date = new Date()): string {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

// Mock user data
export const mockUser: User = {
  id: 1,
  username: '小明',
  role: 'user',
  currentStage: 'recover'
}

export const mockCoach: User = {
  id: 100,
  username: '张教练',
  role: 'coach'
}

// Mock assessments
export const mockAssessments: Assessment[] = [
  {
    id: 1,
    userId: 1,
    injuryDate: '2026-04-15',
    injuryCause: '打篮球时扭伤',
    painScore: 5,
    hasSwelling: false,
    walkPain: false,
    canJog: true,
    canSingleStand: true,
    canSingleHeel: true,
    canJump: false,
    hasInstability: true,
    hasSeenDoctor: true,
    doctorRestricted: false,
    targetSport: '篮球',
    mainConcern: '担心再次扭伤',
    suggestedStage: 'recover',
    riskLevel: 'low',
    createdAt: '2026-05-01T10:00:00Z'
  }
]

// Mock checkins — 最近一条故意设为 2026-05-05，留出今日（2026-05-10）空档以便验证打卡表单
export const mockCheckins: Checkin[] = [
  { id: 1, userId: 1, checkinDate: '2026-05-05', stage: 'recover', painScore: 3, swellingStatus: 'none', note: '状态不错', riskLevel: 'low', createdAt: '2026-05-05T08:00:00Z' },
  { id: 2, userId: 1, checkinDate: '2026-05-04', stage: 'recover', painScore: 4, swellingStatus: 'none', riskLevel: 'low', createdAt: '2026-05-04T08:00:00Z' },
  { id: 3, userId: 1, checkinDate: '2026-05-03', stage: 'recover', painScore: 5, swellingStatus: 'reduced', riskLevel: 'low', createdAt: '2026-05-03T08:00:00Z' },
  { id: 4, userId: 1, checkinDate: '2026-05-02', stage: 'recover', painScore: 6, swellingStatus: 'none', riskLevel: 'low', createdAt: '2026-05-02T08:00:00Z' },
  { id: 5, userId: 1, checkinDate: '2026-05-01', stage: 'protect', painScore: 8, swellingStatus: 'increased', riskLevel: 'high', createdAt: '2026-05-01T08:00:00Z' }
]

// Mock training logs
export const mockTrainingLogs: TrainingLog[] = [
  {
    id: 1,
    userId: 1,
    logDate: '2026-05-10',
    stage: 'recover',
    content: '完成单脚站立练习 3 组，每组 30 秒；完成提踵练习 3 组，每组 15 次',
    completionStatus: 'completed',
    painScore: 3,
    swellingChange: 'none',
    instabilityStatus: 'slight',
    fatigueLever: 2,
    note: '感觉比昨天稳定了一些',
    needCoachReview: false,
    riskLevel: 'low',
    createdAt: '2026-05-10T18:00:00Z'
  },
  {
    id: 2,
    userId: 1,
    logDate: '2026-05-09',
    stage: 'recover',
    content: '完成单脚站立练习，提踵练习部分完成',
    completionStatus: 'partial',
    painScore: 4,
    swellingChange: 'none',
    instabilityStatus: 'slight',
    fatigueLever: 3,
    needCoachReview: true,
    riskLevel: 'low',
    createdAt: '2026-05-09T18:00:00Z'
  }
]

// Mock tickets
export const mockTickets: Ticket[] = [
  {
    id: 1,
    userId: 1,
    title: '疼痛评分较高 (8分)',
    description: '打卡时疼痛评分达到 8 分',
    triggerType: 'checkin',
    triggerId: 5,
    status: 'replied',
    riskLevel: 'high',
    createdAt: '2026-05-06T08:00:00Z',
    updatedAt: '2026-05-06T10:00:00Z'
  },
  {
    id: 2,
    userId: 1,
    title: '关于重返篮球的咨询',
    description: '想了解什么时候可以恢复篮球训练',
    triggerType: 'manual',
    status: 'pending',
    riskLevel: 'low',
    createdAt: '2026-05-08T14:00:00Z',
    updatedAt: '2026-05-08T14:00:00Z'
  }
]

// Mock conversations
export const mockConversations: Conversation[] = [
  {
    id: 1,
    userId: 1,
    title: '关于恢复期训练',
    createdAt: '2026-05-08T10:00:00Z',
    updatedAt: '2026-05-08T10:30:00Z'
  }
]

// Mock messages
export const mockMessages: Message[] = [
  {
    id: 1,
    conversationId: 1,
    role: 'user',
    content: '恢复期应该做哪些训练？',
    createdAt: '2026-05-08T10:00:00Z'
  },
  {
    id: 2,
    conversationId: 1,
    role: 'assistant',
    content: '在恢复期，建议进行以下训练：\n\n1. **单脚站立练习**：每组30秒，每天3组\n2. **提踵练习**：每组15次，每天3组\n3. **轻度平衡训练**：使用平衡垫站立\n\n注意事项：\n- 训练时如感到疼痛，请立即停止\n- 每次训练后记录疼痛评分\n- 如疼痛评分超过5分，建议减少训练量\n\n以上建议仅供参考，不构成医学诊断。如有疼痛加重或其他异常，请及时就医。',
    intentType: 'stage',
    sourceType: 'rag',
    createdAt: '2026-05-08T10:00:05Z'
  }
]

// Mock knowledge docs
export const mockKnowledgeDocs: KnowledgeDoc[] = [
  {
    id: 1,
    title: '脚踝扭伤康复指南',
    filePath: '/uploads/knowledge/guide.md',
    qaCount: 15,
    chunkCount: 32,
    uploaderId: 100,
    uploaderName: '张教练',
    createdAt: '2026-05-01T09:00:00Z'
  },
  {
    id: 2,
    title: '常见问题解答',
    filePath: '/uploads/knowledge/faq.md',
    qaCount: 25,
    chunkCount: 18,
    uploaderId: 100,
    uploaderName: '张教练',
    createdAt: '2026-05-02T09:00:00Z'
  }
]

// Mock dashboard data
export const mockDashboardData: DashboardData = {
  highRiskUsers: [
    { userId: 1, username: '小明', openTicketCount: 1 }
  ],
  pendingTickets: [
    { id: 2, userName: '小明', title: '关于重返篮球的咨询', riskLevel: 'low', createdAt: '2026-05-08T14:00:00Z' }
  ],
  needReviewLogs: [
    { id: 2, userName: '小明', logDate: '2026-05-09', painScore: 4 }
  ],
  painIncreasedUsers: [],
  inactiveUsers: [
    { userId: 3, username: '小张', lastCheckinDate: '2026-05-05', daysInactive: 5 }
  ],
  recentVideos: [],
  stats: {
    totalUsers: 10,
    active7d: 8,
    pendingTicketCount: 1
  }
}

// Mock user stats
export const mockUserStats: UserStats = {
  totalCheckins: 15,
  consecutiveCheckins: 5,
  totalLogs: 8,
  latestPainScore: 3,
  stageProgress: {
    stage: '恢复期',
    days: 10
  }
}

// Mock API functions
export async function mockLogin(username: string, password: string) {
  await delay(500)
  initMockUsersIfNeeded()

  // 教练端登录逻辑保持不变，不走学员 mock users 表
  if (username === 'coach' && password === '123456') {
    return { ...mockCoach, token: 'mock-coach-token' }
  }

  const stored = findMockUser(username)
  if (!stored || stored.password !== password) {
    throw new Error('用户名或密码错误')
  }

  return {
    ...mockUser,
    id: stored.id,
    username: stored.username,
    token: 'mock-user-token'
  }
}

export async function mockRegister(username: string, password: string) {
  await delay(500)
  initMockUsersIfNeeded()
  const stored = addMockUser(username, password)
  return {
    ...mockUser,
    id: stored.id,
    username: stored.username,
    token: 'mock-user-token'
  }
}

export async function mockChangePassword(
  username: string,
  currentPassword: string,
  newPassword: string
) {
  await delay(400)
  if (!username?.trim()) {
    throw new Error('当前用户不存在，请重新登录')
  }
  if (!currentPassword || !newPassword) {
    throw new Error('请填写完整密码信息')
  }
  updateMockUserPassword(username, currentPassword, newPassword)
  return { success: true }
}

export async function mockGetCurrentUser() {
  await delay(300)
  return mockUser
}

export async function mockGetCheckins() {
  await delay(300)
  return mockCheckins
}

export async function mockGetTodayCheckin() {
  await delay(300)
  const today = localDateStr()
  return mockCheckins.find(c => c.checkinDate === today) || null
}

export async function mockCreateCheckin(painScore: number, note?: string) {
  await delay(500)
  const today = localDateStr()
  const newCheckin: Checkin = {
    id: mockCheckins.length + 1,
    userId: 1,
    checkinDate: today,
    stage: 'recover',
    painScore,
    note,
    riskLevel: painScore >= 8 ? 'high' : painScore >= 7 ? 'medium' : 'low',
    createdAt: new Date().toISOString()
  }
  mockCheckins.unshift(newCheckin)
  return newCheckin
}

export async function mockGetTrainingLogs() {
  await delay(300)
  return mockTrainingLogs
}

export async function mockGetTrainingLog(id: number) {
  await delay(300)
  return mockTrainingLogs.find(l => l.id === id)
}

export async function mockCreateTrainingLog(data: Partial<TrainingLog>) {
  await delay(500)
  const newLog: TrainingLog = {
    id: mockTrainingLogs.length + 1,
    userId: 1,
    logDate: data.logDate || localDateStr(),
    stage: data.stage || 'recover',
    content: data.content || '',
    completionStatus: data.completionStatus || 'completed',
    painScore: data.painScore || 0,
    swellingChange: data.swellingChange || 'none',
    instabilityStatus: data.instabilityStatus || 'none',
    fatigueLever: data.fatigueLever || 1,
    note: data.note,
    needCoachReview: data.needCoachReview || false,
    riskLevel: (data.swellingChange === 'increased' || (data.painScore && data.painScore >= 8)) ? 'high' : 'low',
    createdAt: new Date().toISOString()
  }
  mockTrainingLogs.unshift(newLog)
  return newLog
}

export async function mockGetTickets(status?: string) {
  await delay(300)
  if (status) {
    return mockTickets.filter(t => t.status === status)
  }
  return mockTickets
}

export async function mockGetTicket(id: number) {
  await delay(300)
  return mockTickets.find(t => t.id === id)
}

export async function mockGetConversations() {
  await delay(300)
  return mockConversations
}

export async function mockGetMessages(conversationId: number) {
  await delay(300)
  return mockMessages.filter(m => m.conversationId === conversationId)
}

export async function mockSendMessage(conversationId: number, content: string) {
  await delay(1000)
  const userMessage: Message = {
    id: mockMessages.length + 1,
    conversationId,
    role: 'user',
    content,
    createdAt: new Date().toISOString()
  }
  mockMessages.push(userMessage)

  const aiResponse: Message = {
    id: mockMessages.length + 1,
    conversationId,
    role: 'assistant',
    content: `感谢你的提问。关于"${content}"，以下是一些建议：\n\n建议您根据自己的疼痛情况和恢复阶段来调整训练计划。如果有任何不适，请及时停止训练并咨询教练。\n\n以上建议仅供参考，不构成医学诊断。如有疼痛加重或其他异常，请及时就医。`,
    intentType: 'normal',
    sourceType: 'rag',
    createdAt: new Date().toISOString()
  }
  mockMessages.push(aiResponse)

  return { userMessage, aiResponse }
}

export async function mockGetAssessments() {
  await delay(300)
  return mockAssessments
}

export async function mockCreateAssessment(data: Partial<Assessment>) {
  await delay(500)
  const riskLevel: 'high' | 'medium' | 'low' =
    (data.painScore && data.painScore >= 8) || data.doctorRestricted ? 'high' :
    (data.hasSwelling && data.painScore && data.painScore >= 6) ? 'medium' : 'low'

  let suggestedStage: 'protect' | 'recover' | 'strengthen' | 'return' = 'protect'
  if (data.painScore && data.painScore < 3 && data.canJump && !data.hasInstability) {
    suggestedStage = 'return'
  } else if (data.canJog && data.canSingleHeel && (!data.painScore || data.painScore < 5)) {
    suggestedStage = 'strengthen'
  } else if (!data.walkPain && data.canSingleStand) {
    suggestedStage = 'recover'
  }

  const newAssessment: Assessment = {
    id: mockAssessments.length + 1,
    userId: 1,
    injuryDate: data.injuryDate || '',
    injuryCause: data.injuryCause || '',
    painScore: data.painScore || 0,
    hasSwelling: data.hasSwelling || false,
    walkPain: data.walkPain || false,
    canJog: data.canJog || false,
    canSingleStand: data.canSingleStand || false,
    canSingleHeel: data.canSingleHeel || false,
    canJump: data.canJump || false,
    hasInstability: data.hasInstability || false,
    hasSeenDoctor: data.hasSeenDoctor || false,
    doctorRestricted: data.doctorRestricted || false,
    targetSport: data.targetSport || '',
    mainConcern: data.mainConcern || '',
    suggestedStage,
    riskLevel,
    createdAt: new Date().toISOString()
  }
  mockAssessments.unshift(newAssessment)
  return newAssessment
}

export async function mockGetUserStats() {
  await delay(300)
  return mockUserStats
}

export async function mockGetDashboardData() {
  await delay(300)
  return mockDashboardData
}

export async function mockGetKnowledgeDocs() {
  await delay(300)
  return mockKnowledgeDocs
}

export async function mockUploadKnowledgeDoc(file: File) {
  await delay(1000)
  const newDoc: KnowledgeDoc = {
    id: mockKnowledgeDocs.length + 1,
    title: file.name.replace('.md', ''),
    filePath: `/uploads/knowledge/${file.name}`,
    qaCount: Math.floor(Math.random() * 20) + 5,
    chunkCount: Math.floor(Math.random() * 30) + 10,
    uploaderId: 100,
    uploaderName: '张教练',
    createdAt: new Date().toISOString()
  }
  mockKnowledgeDocs.push(newDoc)
  return newDoc
}

export async function mockDeleteKnowledgeDoc(id: number) {
  await delay(500)
  const index = mockKnowledgeDocs.findIndex(d => d.id === id)
  if (index > -1) {
    mockKnowledgeDocs.splice(index, 1)
  }
  return { success: true }
}

// ============ Coach API Functions ============

export async function mockCoachLogin(username: string, _password: string) {
  await delay(500)
  if (_password === 'local-assessment-fixture-only') {
    return {
      token: 'mock-coach-token',
      user: { ...mockCoach, username }
    }
  }
  return null
}

// Mock all users for coach
const mockAllUsers = [
  { id: 1, username: '小明', phone: '00000008001', currentStage: 'recover', riskLevel: 'low', lastActiveAt: '2026-05-10T08:00:00Z', latestPainScore: 3 },
  { id: 2, username: '小红', phone: '00000008002', currentStage: 'strengthen', riskLevel: 'medium', lastActiveAt: '2026-05-09T08:00:00Z', latestPainScore: 5 },
  { id: 3, username: '小张', phone: '00000008003', currentStage: 'protect', riskLevel: 'high', lastActiveAt: '2026-05-05T08:00:00Z', latestPainScore: 8 },
  { id: 4, username: '小李', phone: '00000008004', currentStage: 'return', riskLevel: 'low', lastActiveAt: '2026-05-10T10:00:00Z', latestPainScore: 2 },
  { id: 5, username: '小王', currentStage: 'recover', riskLevel: 'low', lastActiveAt: '2026-05-08T08:00:00Z', latestPainScore: 4 }
]

export async function mockGetCoachDashboard() {
  await delay(300)
  return {
    pendingTickets: 2,
    highRiskTickets: 1,
    todayCheckins: 8,
    totalUsers: mockAllUsers.length,
    recentTickets: [
      { id: 1, title: '疼痛评分较高 (8分)', userName: '小张', riskLevel: 'high', createdAt: '2026-05-06T08:00:00Z' },
      { id: 2, title: '关于重返篮球的咨询', userName: '小明', riskLevel: 'low', createdAt: '2026-05-08T14:00:00Z' }
    ],
    recentLogs: [
      { id: 1, userId: 1, userName: '小明', logDate: '2026-05-10', stage: 'recover', painScore: 3 },
      { id: 2, userId: 2, userName: '小红', logDate: '2026-05-09', stage: 'strengthen', painScore: 5 }
    ],
    recentAssessments: [
      { id: 1, userId: 1, userName: '小明', riskLevel: 'low', createdAt: '2026-05-01T10:00:00Z' }
    ]
  }
}

export async function mockGetAllUsers() {
  await delay(300)
  return mockAllUsers
}

export async function mockGetUserDetail(userId: number) {
  await delay(400)
  const user = mockAllUsers.find(u => u.id === userId)
  if (!user) return null

  return {
    user,
    stats: {
      totalCheckins: 15,
      consecutiveCheckins: 5,
      totalLogs: 8
    },
    assessment: userId === 1 ? {
      id: 1,
      injurySide: 'right',
      injuryDate: '2026-04-15',
      hadSurgery: false,
      currentPainScore: 3,
      recommendedStage: 'recover',
      riskLevel: 'low'
    } : null,
    recentCheckin: { id: 1, checkinDate: '2026-05-10', painScore: 3, note: '今天感觉不错' },
    recentLog: { id: 1, logDate: '2026-05-10', stage: 'recover', completionStatus: 'completed', painScore: 3 },
    checkins: mockCheckins.filter(c => c.userId === userId || userId === 1),
    logs: mockTrainingLogs.filter(l => l.userId === userId || userId === 1),
    tickets: mockTickets.filter(t => t.userId === userId || userId === 1),
    messages: mockMessages,
    videos: [],
    pendingTickets: mockTickets.filter(t => (t.userId === userId || userId === 1) && t.status === 'pending'),
    assessments: mockAssessments.filter(a => a.userId === userId || userId === 1)
  }
}

// Mock all tickets with user info
export async function mockGetAllTickets() {
  await delay(300)
  return mockTickets.map(t => ({
    ...t,
    userName: mockAllUsers.find(u => u.id === t.userId)?.username || '学员'
  }))
}

export async function mockGetTicketDetail(ticketId: number) {
  await delay(300)
  const ticket = mockTickets.find(t => t.id === ticketId)
  if (!ticket) return null

  const user = mockAllUsers.find(u => u.id === ticket.userId)

  return {
    ticket,
    user: user || { id: ticket.userId, username: '学员', currentStage: 'recover' },
    contextData: ticket.triggerType === 'checkin' ? {
      type: 'checkin',
      painScore: 8,
      date: '2026-05-06'
    } : null,
    replies: ticket.status !== 'pending' ? [
      {
        id: 1,
        content: '已收到您的反馈，建议您暂时减少训练强度，保持观察。如疼痛持续或加重，请及时就医。',
        createdAt: '2026-05-06T10:00:00Z',
        coachName: '张教练'
      }
    ] : []
  }
}

// Knowledge base
export async function mockGetKnowledgeBase() {
  await delay(300)
  return {
    categories: [
      { id: 1, name: '训练指导' },
      { id: 2, name: '康复知识' },
      { id: 3, name: '常见问题' },
      { id: 4, name: '风险预警' }
    ],
    entries: [
      { id: 1, categoryId: 1, question: '恢复期应该做哪些训练？', answer: '恢复期建议进行单脚站立练习、提踵练习、轻度平衡训练等。每组训练30秒到15次，每天3组。训练时如感到疼痛，请立即停止。', createdAt: '2026-05-01T09:00:00Z' },
      { id: 2, categoryId: 1, question: '什么时候可以开始跑步？', answer: '当您可以无痛完成单脚跳跃测试、单脚提踵30次以上，且疼痛评分持续低于3分时，可以尝试开始轻跑。建议从快走开始，逐步过渡到慢跑。', createdAt: '2026-05-01T09:00:00Z' },
      { id: 3, categoryId: 2, question: '脚踝扭伤后多久可以恢复？', answer: '一般轻度扭伤需要2-4周，中度扭伤需要4-8周，重度扭伤可能需要8周以上。具体恢复时间因人而异，建议遵循教练指导逐步恢复。', createdAt: '2026-05-01T09:00:00Z' },
      { id: 4, categoryId: 3, question: '训练时感到疼痛怎么办？', answer: '如训练时疼痛评分超过5分，建议立即停止当前训练。可以进行冰敷15-20分钟，并在打卡时记录疼痛情况。如疼痛持续或加重，建议就医检查。', createdAt: '2026-05-01T09:00:00Z' },
      { id: 5, categoryId: 4, question: '什么情况需要立即就医？', answer: '以下情况建议立即就医：1.脚踝严重肿胀；2.无法负重行走；3.疼痛剧烈（评分8分以上）；4.出现麻木或刺痛感；5.受伤部位变色（发紫或发黑）。', createdAt: '2026-05-01T09:00:00Z' }
    ]
  }
}
