import api from './index'

export function getAssessments(params?: any): Promise<any> {
  return api.get('/assessments/', { params })
}

export function createAssessment(data: any): Promise<any> {
  return api.post('/assessments/', data)
}
