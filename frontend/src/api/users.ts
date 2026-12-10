import { isAxiosError } from 'axios'
import api from './index'
import type { BackendUser, UserRegisterPayload, UserStatus } from './types'
import { mapBackendUserToStore } from '@/utils/authUser'

export function readApiError(error: unknown, fallback: string): string {
  if (isAxiosError<{ detail?: unknown }>(error)) {
    if (!error.response || error.response.status >= 500) return fallback
    const detail = error.response.data?.detail
    const messages: Record<string, string> = {
      'invalid credentials': '账号或密码不正确',
      'coach access requires approval': '教练账号尚未开通，请联系训练营管理员',
      'coach access required': '请使用已开通的教练账号登录',
      'student access required': '请在教练端登录此账号',
      'foundation screening is not satisfied': '学员的训练许可尚未确认，请先完成筛查',
      'camp decision is not valid for current state': '营别状态已改变，请刷新后再确认'
    }
    if (typeof detail === 'string') return messages[detail] ?? detail
  }
  return fallback
}

export function registerUser(data: UserRegisterPayload): Promise<void> {
  return api.post('/users/register', data)
}

export async function loginUser(account: string, password: string, role: 'student' | 'coach'): Promise<void> {
  const credentials = { password, expected_role: role }
  try {
    await api.post('/users/login', { ...credentials, nickname: account })
  } catch (error) {
    if (
      !isAxiosError(error) ||
      error.response?.status !== 401 ||
      !/^\+?[\d\s-]{6,20}$/.test(account)
    ) {
      throw error
    }
    await api.post('/users/login', { ...credentials, phone: account })
  }
}

export function getUserStatus(): Promise<UserStatus> {
  return api.get('/users/status')
}

export function getCurrentUser(): Promise<BackendUser> {
  return api.get('/users/me')
}

export async function getCurrentSessionUser() {
  return mapBackendUserToStore(await getCurrentUser())
}

export function logoutUser(): Promise<void> {
  return api.post('/users/logout')
}

export function changePassword(data: {
  current_password: string
  new_password: string
  confirm_password: string
}): Promise<void> {
  return api.post('/users/reset-password', data)
}
