import api from './index'
import type { CheckinCreatePayload } from './types'

export function getCheckins(params?: any): Promise<any> {
  return api.get('/checkins/', { params })
}

export function createCheckin(data: CheckinCreatePayload): Promise<any> {
  return api.post('/checkins/', data)
}
