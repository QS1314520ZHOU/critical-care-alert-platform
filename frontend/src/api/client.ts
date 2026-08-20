import axios, { type AxiosInstance, type AxiosResponse } from 'axios'

export interface ApiError {
  error: string
  detail?: string
  code?: string
  status: number
}

export function createApiClient(): AxiosInstance {
  const instance = axios.create({
    baseURL: '/api/v1',
    timeout: 15000,
    headers: {
      'Content-Type': 'application/json'
    }
  })

  // Request interceptor: inject Demo Actor Headers & Correlation ID
  instance.interceptors.request.use((config) => {
    // Generate correlation ID
    const correlationId = 'corr_' + Math.random().toString(36).substring(2, 11)
    config.headers['X-Correlation-Id'] = correlationId

    // Retrieve active session from localStorage or use defaults
    const actorId = localStorage.getItem('ccalert_actor_id') || 'demo-clinician-001'
    const orgId = localStorage.getItem('ccalert_org_id') || 'org-demo'
    const facilityId = localStorage.getItem('ccalert_facility_id') || 'fac-demo'
    const roles = localStorage.getItem('ccalert_roles') || 'clinician,nurse'

    config.headers['X-Demo-Actor-Id'] = actorId
    config.headers['X-Demo-Org-Id'] = orgId
    config.headers['X-Demo-Facility-Id'] = facilityId
    config.headers['X-Demo-Actor-Roles'] = roles

    return config
  })

  // Response interceptor: normalize error format
  instance.interceptors.response.use(
    (response: AxiosResponse) => response,
    (error) => {
      const status = error.response?.status || 500
      const data = error.response?.data || {}
      const normalizedError: ApiError = {
        status,
        error: data.error || error.message || '网络或服务器错误',
        detail: data.detail || '',
        code: data.code || ''
      }
      return Promise.reject(normalizedError)
    }
  )

  return instance
}

export const apiClient = createApiClient()
