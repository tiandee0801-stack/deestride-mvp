import api from './index'

export function getCoachReplies(params: any): Promise<any> {
  return api.get('/coach/replies/', { params })
}
