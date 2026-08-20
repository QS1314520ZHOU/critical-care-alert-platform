import { apiClient } from './client'
import type {
  AuditEventDTO,
  AuditListResponseDTO,
  ClinicalTaskDTO,
  DataScopeDTO,
  EventHistoryItemDTO,
  MonitoringDashboardResponseDTO,
  MonitoringSummaryDTO,
  NotificationDTO,
  PatientRiskSummaryDTO,
  PermissionDTO,
  RiskEventDTO,
  RoleDTO,
  TaskStatusCountsDTO,
  UserRoleDTO
} from '../types/api'

// ---------------------------------------------------------------------------
// Risk Events & Clinical Workbench
// ---------------------------------------------------------------------------

export const eventsApi = {
  async listPatients(): Promise<PatientRiskSummaryDTO[]> {
    const res = await apiClient.get('/risk-patients')
    return res.data.patients || []
  },

  async listEvents(patientId?: string): Promise<RiskEventDTO[]> {
    if (patientId) {
      const res = await apiClient.get<RiskEventDTO[]>(`/patients/${patientId}/events`)
      return res.data
    }
    const res = await apiClient.get('/risk-events')
    return res.data.events || []
  },

  async getEvent(eventId: string): Promise<RiskEventDTO> {
    const res = await apiClient.get<RiskEventDTO>(`/risk-events/${eventId}`)
    return res.data
  },

  async getEventHistory(eventId: string): Promise<EventHistoryItemDTO[]> {
    const res = await apiClient.get<EventHistoryItemDTO[]>(`/risk-events/${eventId}/history`)
    return res.data
  },

  async acknowledge(eventId: string, note?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/acknowledge`, { note })
    return res.data
  },

  async startAssessment(eventId: string, note?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/start-assessment`, { note })
    return res.data
  },

  async recordAction(
    eventId: string,
    actionType: string,
    description: string,
    ordersPlaced: string[] = [],
    note?: string
  ): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/actions`, {
      action_type: actionType,
      description,
      orders_placed: ordersPlaced,
      note
    })
    return res.data
  },

  async scheduleReview(eventId: string, reviewMinutes: number, note?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/schedule-review`, {
      review_minutes: reviewMinutes,
      note
    })
    return res.data
  },

  async resolve(eventId: string, reason: string, note?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/resolve`, {
      reason,
      note
    })
    return res.data
  },

  async dismiss(eventId: string, note?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/dismiss`, { note })
    return res.data
  },

  async cancel(eventId: string, note?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/cancel`, { note })
    return res.data
  },

  async reopen(eventId: string, reason: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/reopen`, { reason })
    return res.data
  },

  async escalate(eventId: string, toPriority: string, reason?: string): Promise<RiskEventDTO> {
    const res = await apiClient.post<RiskEventDTO>(`/risk-events/${eventId}/escalate`, {
      to_priority: toPriority,
      reason
    })
    return res.data
  }
}

// ---------------------------------------------------------------------------
// Clinical Tasks
// ---------------------------------------------------------------------------

export const tasksApi = {
  async list(filters?: { status?: string; priority?: string; patient_id?: string }): Promise<ClinicalTaskDTO[]> {
    const res = await apiClient.get('/tasks', { params: filters })
    return res.data.tasks || []
  },

  async myTasks(): Promise<ClinicalTaskDTO[]> {
    const res = await apiClient.get('/tasks/my')
    return res.data.tasks || []
  },

  async availableTasks(): Promise<ClinicalTaskDTO[]> {
    const res = await apiClient.get('/tasks/available')
    return res.data.tasks || []
  },

  async getSlaStatus(): Promise<{ overdue_count: number; due_soon_count: number; overdue_tasks: any[]; due_soon_tasks: any[] }> {
    const res = await apiClient.get('/tasks/sla/status')
    return res.data
  },

  async getStatusCounts(): Promise<TaskStatusCountsDTO> {
    const res = await apiClient.get<TaskStatusCountsDTO>('/tasks/status-counts')
    return res.data
  },

  async getTask(taskId: string): Promise<ClinicalTaskDTO> {
    const res = await apiClient.get<ClinicalTaskDTO>(`/tasks/${taskId}`)
    return res.data
  },

  async assign(taskId: string, assigneeId: string): Promise<ClinicalTaskDTO> {
    const res = await apiClient.post<ClinicalTaskDTO>(`/tasks/${taskId}/assign`, { assignee_id: assigneeId })
    return res.data
  },

  async start(taskId: string): Promise<ClinicalTaskDTO> {
    const res = await apiClient.post<ClinicalTaskDTO>(`/tasks/${taskId}/start`)
    return res.data
  },

  async complete(taskId: string, completionNotes?: string): Promise<ClinicalTaskDTO> {
    const res = await apiClient.post<ClinicalTaskDTO>(`/tasks/${taskId}/complete`, { completion_notes: completionNotes })
    return res.data
  },

  async reassign(taskId: string, newAssigneeId: string, reason: string): Promise<ClinicalTaskDTO> {
    const res = await apiClient.post<ClinicalTaskDTO>(`/tasks/${taskId}/reassign`, {
      new_assignee_id: newAssigneeId,
      reason
    })
    return res.data
  },

  async handoff(taskId: string, toActorId: string, handoffNotes: string): Promise<ClinicalTaskDTO> {
    const res = await apiClient.post<ClinicalTaskDTO>(`/tasks/${taskId}/handoff`, {
      to_actor_id: toActorId,
      handoff_notes: handoffNotes
    })
    return res.data
  }
}

// ---------------------------------------------------------------------------
// Notifications
// ---------------------------------------------------------------------------

export const notificationsApi = {
  async list(filters?: { is_read?: boolean; severity?: string; limit?: number }): Promise<NotificationDTO[]> {
    const res = await apiClient.get<NotificationDTO[]>('/notifications', { params: filters })
    return res.data
  },

  async unreadCount(): Promise<{ unread_count: number }> {
    const res = await apiClient.get<{ unread_count: number }>('/notifications/unread-count')
    return res.data
  },

  async markRead(notificationId: string): Promise<void> {
    await apiClient.post(`/notifications/${notificationId}/read`)
  },

  async acknowledge(notificationId: string): Promise<void> {
    await apiClient.post(`/notifications/${notificationId}/acknowledge`)
  }
}

// ---------------------------------------------------------------------------
// Monitoring Dashboard
// ---------------------------------------------------------------------------

export const monitoringApi = {
  async getSummary(facilityId?: string): Promise<MonitoringSummaryDTO> {
    const res = await apiClient.get<MonitoringSummaryDTO>('/monitoring/summary', { params: { facility_id: facilityId } })
    return res.data
  },

  async getDashboard(params?: {
    facility_id?: string
    ward_id?: string
    severity?: string
    trend?: string
    page?: number
    page_size?: number
  }): Promise<MonitoringDashboardResponseDTO> {
    const res = await apiClient.get<MonitoringDashboardResponseDTO>('/monitoring/dashboard', { params })
    return res.data
  }
}

// ---------------------------------------------------------------------------
// RBAC & Platform Governance
// ---------------------------------------------------------------------------

export const rbacApi = {
  async listPermissions(): Promise<PermissionDTO[]> {
    const res = await apiClient.get<PermissionDTO[]>('/rbac/permissions')
    return res.data
  },

  async listRoles(): Promise<RoleDTO[]> {
    const res = await apiClient.get<RoleDTO[]>('/rbac/roles')
    return res.data
  },

  async createRole(payload: { name: string; display_name: string; description?: string; permission_ids?: string[] }): Promise<RoleDTO> {
    const res = await apiClient.post<RoleDTO>('/rbac/roles', payload)
    return res.data
  },

  async getRole(roleId: string): Promise<RoleDTO> {
    const res = await apiClient.get<RoleDTO>(`/rbac/roles/${roleId}`)
    return res.data
  },

  async updateRole(roleId: string, payload: { display_name?: string; description?: string; permission_ids?: string[] }): Promise<RoleDTO> {
    const res = await apiClient.put<RoleDTO>(`/rbac/roles/${roleId}`, payload)
    return res.data
  },

  async deleteRole(roleId: string): Promise<void> {
    await apiClient.delete(`/rbac/roles/${roleId}`)
  },

  async getUserRoles(userId: string): Promise<RoleDTO[]> {
    const res = await apiClient.get<RoleDTO[]>(`/rbac/users/${userId}/roles`)
    return res.data
  },

  async assignUserRole(userId: string, roleId: string): Promise<UserRoleDTO> {
    const res = await apiClient.post<UserRoleDTO>(`/rbac/users/${userId}/roles`, { role_id: roleId })
    return res.data
  },

  async revokeUserRole(userId: string, roleId: string): Promise<void> {
    await apiClient.delete(`/rbac/users/${userId}/roles/${roleId}`)
  },

  async getUserPermissions(userId: string): Promise<PermissionDTO[]> {
    const res = await apiClient.get<PermissionDTO[]>(`/rbac/users/${userId}/permissions`)
    return res.data
  },

  async getUserDataScopes(userId: string): Promise<DataScopeDTO[]> {
    const res = await apiClient.get<DataScopeDTO[]>(`/rbac/users/${userId}/data-scopes`)
    return res.data
  },

  async createUserDataScope(userId: string, payload: { level: string; facility_ids?: string[]; department_ids?: string[]; ward_ids?: string[] }): Promise<DataScopeDTO> {
    const res = await apiClient.post<DataScopeDTO>(`/rbac/users/${userId}/data-scopes`, payload)
    return res.data
  },

  async deleteDataScope(scopeId: string): Promise<void> {
    await apiClient.delete(`/rbac/data-scopes/${scopeId}`)
  }
}

// ---------------------------------------------------------------------------
// Audit Log
// ---------------------------------------------------------------------------

export const auditApi = {
  async listEvents(params?: {
    actor_id?: string
    resource?: string
    action?: string
    start_time?: string
    end_time?: string
    limit?: number
    cursor?: string
  }): Promise<AuditListResponseDTO> {
    const res = await apiClient.get<AuditListResponseDTO>('/audit/events', { params })
    return res.data
  },

  async getEvent(auditId: string): Promise<AuditEventDTO> {
    const res = await apiClient.get<AuditEventDTO>(`/audit/events/${auditId}`)
    return res.data
  }
}

// ---------------------------------------------------------------------------
// Demo Replay
// ---------------------------------------------------------------------------

export const demoApi = {
  async listScenarios(): Promise<string[]> {
    const res = await apiClient.get<string[]>('/demo/scenarios')
    return res.data
  },

  async replay(scenario: string): Promise<Record<string, unknown>> {
    const res = await apiClient.post<Record<string, unknown>>(`/demo/timelines/${scenario}/replay`)
    return res.data
  }
}
// ---------------------------------------------------------------------------
// RRT/MET 快速反应团队
// ---------------------------------------------------------------------------

export interface RrtCreateRequest {
  patient_id: string
  encounter_id: string
  event_id?: string
  patient_name?: string
  patient_age?: number
  patient_gender?: string
  bed_code?: string
  dept_code?: string
  dept_name?: string
  trigger_type?: string
  trigger_reason?: string
  severity?: string
  event_type?: string
}

export interface RrtTransitionPayload {
  target_status: string
  expected_version: number
  note?: string
  team_leader_id?: string
  team_members?: Array<{ actor_id: string; name: string; role: string; department?: string }>
}

export const rrtApi = {
  async listCalls(params?: { dept_code?: string; severity?: string }) {
    const res = await apiClient.get('/rrt/calls', { params })
    return { calls: res.data.calls || [], total_count: res.data.total_count || 0 }
  },

  async getCall(callId: string) {
    const res = await apiClient.get(`/rrt/calls/${callId}`)
    return res.data as any
  },

  async createCall(payload: RrtCreateRequest) {
    const res = await apiClient.post('/rrt/calls', payload)
    return res.data as any
  },

  async transition(callId: string, payload: RrtTransitionPayload) {
    const res = await apiClient.post(`/rrt/calls/${callId}/transition`, payload)
    return res.data as any
  },

  async getTimeline(callId: string) {
    const res = await apiClient.get(`/rrt/calls/${callId}/timeline`)
    return res.data as { call_id: string; entries: any[] }
  },

  async getStats() {
    const res = await apiClient.get('/rrt/stats')
    return res.data as { active_count: number; avg_response_time_seconds: number; success_rate: number }
  }
}

// ---------------------------------------------------------------------------
// M5: Consultation (危急会诊)
// ---------------------------------------------------------------------------

export const consultationApi = {
  async list(params?: { dept_code?: string; target_dept?: string; severity?: string }) {
    const res = await apiClient.get('/consultations', { params })
    return { consultations: res.data.consultations || [], total_count: res.data.total_count || 0 }
  },
  async get(id: string) { return (await apiClient.get(`/consultations/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/consultations', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/consultations/${id}/transition`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/consultations/${id}/timeline`)).data as { consultation_id: string; entries: any[] } },
  async getStats() { return (await apiClient.get('/consultations/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M5: ICU Transfer (ICU 转入)
// ---------------------------------------------------------------------------

export const icuTransferApi = {
  async list(params?: { dept_code?: string; target_icu_code?: string; transfer_type?: string }) {
    const res = await apiClient.get('/icu-transfers', { params })
    return res.data as { transfers: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/icu-transfers/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/icu-transfers', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/icu-transfers/${id}/transition`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/icu-transfers/${id}/timeline`)).data as any },
  async getStats() { return (await apiClient.get('/icu-transfers/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M5: ICU Bed Pool (ICU 床位池)
// ---------------------------------------------------------------------------

export const icuBedApi = {
  async list(icuCode: string, status?: string) {
    const res = await apiClient.get('/icu-beds', { params: { icu_code: icuCode, status } })
    return res.data as { beds: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/icu-beds/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/icu-beds', payload)).data as any },
  async assign(id: string, payload: any) { return (await apiClient.post(`/icu-beds/${id}/assign`, payload)).data as any },
  async release(id: string, version: number) { return (await apiClient.post(`/icu-beds/${id}/release`, null, { params: { expected_version: version } })).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/icu-beds/${id}/transition`, payload)).data as any },
  async getPools() { return (await apiClient.get('/icu-beds/pools')).data as { pools: any[] } },
}

// ---------------------------------------------------------------------------
// M5: Transfer Assessment (转运评估)
// ---------------------------------------------------------------------------

export const transferAssessmentApi = {
  async list() { return (await apiClient.get('/transfer-assessments')).data as { assessments: any[]; total_count: number } },
  async get(id: string) { return (await apiClient.get(`/transfer-assessments/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/transfer-assessments', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/transfer-assessments/${id}/transition`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/transfer-assessments/${id}/timeline`)).data as any },
  async getStats() { return (await apiClient.get('/transfer-assessments/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M5: Rescue Record (抢救记录)
// ---------------------------------------------------------------------------

export const rescueRecordApi = {
  async listActive() { return (await apiClient.get('/rescue-records/active')).data as { records: any[]; total_count: number } },
  async get(id: string) { return (await apiClient.get(`/rescue-records/${id}`)).data as any },
  async start(payload: any) { return (await apiClient.post('/rescue-records', payload)).data as any },
  async addTimeline(id: string, payload: any) { return (await apiClient.post(`/rescue-records/${id}/timeline`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/rescue-records/${id}/timeline`)).data as any },
  async addTeamMember(id: string, payload: any) { return (await apiClient.post(`/rescue-records/${id}/team`, payload)).data as any },
  async getTeam(id: string) { return (await apiClient.get(`/rescue-records/${id}/team`)).data as any },
  async end(id: string, payload: any) { return (await apiClient.post(`/rescue-records/${id}/end`, payload)).data as any },
}

// ---------------------------------------------------------------------------
// M5: Emergency Cart (抢救车管理)
// ---------------------------------------------------------------------------

export const emergencyCartApi = {
  async list(deptCode?: string) { return (await apiClient.get('/emergency-carts', { params: { dept_code: deptCode } })).data as { carts: any[]; total_count: number } },
  async get(id: string) { return (await apiClient.get(`/emergency-carts/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/emergency-carts', payload)).data as any },
  async addItem(id: string, payload: any) { return (await apiClient.post(`/emergency-carts/${id}/items`, payload)).data as any },
  async listItems(id: string) { return (await apiClient.get(`/emergency-carts/${id}/items`)).data as { items: any[]; total_count: number } },
  async check(id: string, payload: any) { return (await apiClient.post(`/emergency-carts/${id}/check`, payload)).data as any },
  async getChecks(id: string) { return (await apiClient.get(`/emergency-carts/${id}/checks`)).data as { records: any[] } },
  async transition(id: string, payload: any) { return (await apiClient.post(`/emergency-carts/${id}/transition`, payload)).data as any },
}
// ---------------------------------------------------------------------------
// M6: Nursing Assessment (护理评估)
// ---------------------------------------------------------------------------

export const nursingApi = {
  async list(filters?: { patient_id?: string; status?: string; dept_code?: string }) {
    const res = await apiClient.get('/nursing/assessments', { params: filters })
    return res.data as { assessments: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/nursing/assessments/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/nursing/assessments', payload)).data as any },
  async update(id: string, payload: any) { return (await apiClient.put(`/nursing/assessments/${id}`, payload)).data as any },
  async complete(id: string, payload: any) { return (await apiClient.post(`/nursing/assessments/${id}/complete`, payload)).data as any },
  async getStats() { return (await apiClient.get('/nursing/assessments/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M6: Perioperative (围术期管理)
// ---------------------------------------------------------------------------

export const perioperativeApi = {
  async list(filters?: { status?: string; surgery_date?: string }) {
    const res = await apiClient.get('/perioperative/surgeries', { params: filters })
    return res.data as { surgeries: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/perioperative/surgeries/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/perioperative/surgeries', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/perioperative/surgeries/${id}/transition`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/perioperative/surgeries/${id}/timeline`)).data as any },
  async getStats() { return (await apiClient.get('/perioperative/surgeries/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M6: Tele-ICU (远程ICU)
// ---------------------------------------------------------------------------

export const teleIcuApi = {
  async list(filters?: { status?: string; icu_code?: string }) {
    const res = await apiClient.get('/tele-icu/consults', { params: filters })
    return res.data as { consults: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/tele-icu/consults/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/tele-icu/consults', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/tele-icu/consults/${id}/transition`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/tele-icu/consults/${id}/timeline`)).data as any },
  async getStats() { return (await apiClient.get('/tele-icu/consults/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M6: Prehospital (院前急救)
// ---------------------------------------------------------------------------

export const prehospitalApi = {
  async list(filters?: { status?: string; severity?: string }) {
    const res = await apiClient.get('/prehospital/cases', { params: filters })
    return res.data as { cases: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/prehospital/cases/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/prehospital/cases', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/prehospital/cases/${id}/transition`, payload)).data as any },
  async getTimeline(id: string) { return (await apiClient.get(`/prehospital/cases/${id}/timeline`)).data as any },
  async getStats() { return (await apiClient.get('/prehospital/cases/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M6: Critical Lab Values (检验危急值)
// ---------------------------------------------------------------------------

export const criticalLabApi = {
  async list(filters?: { patient_id?: string; status?: string; lab_test?: string }) {
    const res = await apiClient.get('/critical-labs/', { params: filters })
    return res.data as { records: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/critical-labs/${id}`)).data as any },
  async acknowledge(id: string, payload: any) { return (await apiClient.post(`/critical-labs/${id}/acknowledge`, payload)).data as any },
  async resolve(id: string, payload: any) { return (await apiClient.post(`/critical-labs/${id}/resolve`, payload)).data as any },
  async getStats() { return (await apiClient.get('/critical-labs/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M7: Data Sources (数据源管理)
// ---------------------------------------------------------------------------

export const dataSourceApi = {
  async list(filters?: { type?: string; status?: string }) {
    const res = await apiClient.get('/data-sources', { params: filters })
    return res.data as { sources: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/data-sources/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/data-sources', payload)).data as any },
  async update(id: string, payload: any) { return (await apiClient.put(`/data-sources/${id}`, payload)).data as any },
  async health(id: string) { return (await apiClient.get(`/data-sources/${id}/health`)).data as any },
  async listHealth() { return (await apiClient.get('/data-sources/health')).data as any },
  async getStats() { return (await apiClient.get('/data-sources/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M7: Mappings (编码映射)
// ---------------------------------------------------------------------------

export const mappingApi = {
  async list(filters?: { source_system?: string; target_system?: string }) {
    const res = await apiClient.get('/mappings', { params: filters })
    return res.data as { mappings: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/mappings/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/mappings', payload)).data as any },
  async update(id: string, payload: any) { return (await apiClient.put(`/mappings/${id}`, payload)).data as any },
  async delete(id: string) { return (await apiClient.delete(`/mappings/${id}`)).data as any },
}

// ---------------------------------------------------------------------------
// M7: Dead Letters (死信)
// ---------------------------------------------------------------------------

export const deadLetterApi = {
  async list(filters?: { source?: string; status?: string }) {
    const res = await apiClient.get('/dead-letters', { params: filters })
    return res.data as { records: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/dead-letters/${id}`)).data as any },
  async retry(id: string) { return (await apiClient.post(`/dead-letters/${id}/retry`)).data as any },
  async dismiss(id: string, payload: any) { return (await apiClient.post(`/dead-letters/${id}/dismiss`, payload)).data as any },
  async getStats() { return (await apiClient.get('/dead-letters/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M7: Data Quality (数据质量)
// ---------------------------------------------------------------------------

export const dataQualityApi = {
  async list(filters?: { severity?: string; source?: string; status?: string }) {
    const res = await apiClient.get('/data-quality', { params: filters })
    return res.data as { issues: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/data-quality/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/data-quality', payload)).data as any },
  async resolve(id: string, payload: any) { return (await apiClient.post(`/data-quality/${id}/resolve`, payload)).data as any },
  async getStats() { return (await apiClient.get('/data-quality/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M11: TDM (治疗药物监测)
// ---------------------------------------------------------------------------

export const tdmApi = {
  async list(filters?: { patient_id?: string; drug?: string }) {
    const res = await apiClient.get('/tdm/records', { params: filters })
    return { records: res.data.items || [], total_count: res.data.total_count || 0 }
  },
  async get(id: string) { return (await apiClient.get(`/tdm/records/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/tdm/records', payload)).data as any },
  async getStats() {
    try { return (await apiClient.get('/tdm/records/stats/summary')).data as any }
    catch { return { total_count: 0, in_range_count: 0, below_count: 0, above_count: 0 } }
  },
}

// ---------------------------------------------------------------------------
// M11: Evidence (循证与科研)
// ---------------------------------------------------------------------------

export const evidenceApi = {
  async list(filters?: { patient_id?: string; topic?: string }) {
    const res = await apiClient.get('/evidence/records', { params: filters })
    return res.data as { records: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/evidence/records/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/evidence/records', payload)).data as any },
  async getStats() { return (await apiClient.get('/evidence/records/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M11: Infection (医院感染)
// ---------------------------------------------------------------------------

export const infectionApi = {
  async list(filters?: { patient_id?: string; status?: string; infection_type?: string }) {
    const res = await apiClient.get('/infection/cases', { params: filters })
    return res.data as { cases: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/infection/cases/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/infection/cases', payload)).data as any },
  async transition(id: string, payload: any) { return (await apiClient.post(`/infection/cases/${id}/transition`, payload)).data as any },
  async getStats() { return (await apiClient.get('/infection/cases/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M11: Prognosis (预后与随访)
// ---------------------------------------------------------------------------

export const prognosisApi = {
  async list(filters?: { patient_id?: string; status?: string }) {
    const res = await apiClient.get('/prognosis/records', { params: filters })
    return res.data as { records: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/prognosis/records/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/prognosis/records', payload)).data as any },
  async update(id: string, payload: any) { return (await apiClient.put(`/prognosis/records/${id}`, payload)).data as any },
  async getStats() { return (await apiClient.get('/prognosis/records/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M12: Digital Twin (数字孪生)
// ---------------------------------------------------------------------------

export const digitalTwinApi = {
  async list(filters?: { patient_id?: string; status?: string }) {
    const res = await apiClient.get('/digital-twin/simulations', { params: filters })
    return res.data as { simulations: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/digital-twin/simulations/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/digital-twin/simulations', payload)).data as any },
  async start(id: string) { return (await apiClient.post(`/digital-twin/simulations/${id}/start`)).data as any },
  async stop(id: string) { return (await apiClient.post(`/digital-twin/simulations/${id}/stop`)).data as any },
  async getStats() { return (await apiClient.get('/digital-twin/simulations/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M12: Insurance (医保与费用)
// ---------------------------------------------------------------------------

export const insuranceApi = {
  async list(filters?: { patient_id?: string; status?: string }) {
    const res = await apiClient.get('/insurance/claims', { params: filters })
    return res.data as { claims: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/insurance/claims/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/insurance/claims', payload)).data as any },
  async update(id: string, payload: any) { return (await apiClient.put(`/insurance/claims/${id}`, payload)).data as any },
  async getStats() { return (await apiClient.get('/insurance/claims/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M11: Research (科研课题)
// ---------------------------------------------------------------------------

export const researchApi = {
  async list(filters?: { topic?: string; status?: string }) {
    const res = await apiClient.get('/research/topics', { params: filters })
    return res.data as { topics: any[]; total_count: number }
  },
  async get(id: string) { return (await apiClient.get(`/research/topics/${id}`)).data as any },
  async create(payload: any) { return (await apiClient.post('/research/topics', payload)).data as any },
  async update(id: string, payload: any) { return (await apiClient.put(`/research/topics/${id}`, payload)).data as any },
  async getStats() { return (await apiClient.get('/research/topics/stats/summary')).data as any },
}

// ---------------------------------------------------------------------------
// M10: Management Dashboard (管理驾驶舱/质量仪表盘)
// ---------------------------------------------------------------------------

export const qualityDashboardApi = {
  async getOverview() { return (await apiClient.get('/quality/dashboard')).data as any },
  async getDeptMetrics(deptCode: string) { return (await apiClient.get(`/quality/dashboard/departments/${deptCode}`)).data as any },
  async listDepartments() { return (await apiClient.get('/quality/dashboard/departments')).data as any },
  async exportReport(format?: string) { return (await apiClient.get('/quality/dashboard/export', { params: { format } })).data as any },
}


