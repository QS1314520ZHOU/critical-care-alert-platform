/**
 * Critical Care Early Warning Platform - API & Domain Types
 */

export type AlertSeverity = 'critical' | 'high' | 'warning' | 'info' | 'ungraded'
export type Priority = 'P0' | 'P1' | 'P2' | 'P3'
export type RiskLevel = 'high' | 'medium' | 'low' | 'unknown'
export type RiskTrend = 'rising' | 'stable' | 'falling' | 'unknown'
export type DataFreshness = 'fresh' | 'delayed' | 'stale' | 'unknown'

export type RiskEventStatus =
  | 'open'
  | 'acknowledged'
  | 'assessing'
  | 'action_in_progress'
  | 'pending_review'
  | 'resolved'
  | 'dismissed_false_positive'
  | 'cancelled_data_error'

export type TaskStatus =
  | 'pending'
  | 'assigned'
  | 'in_progress'
  | 'pending_review'
  | 'completed'
  | 'cancelled'
  | 'overdue'
  | 'escalated'

export interface CurrentActor {
  actor_id: string
  organization_id: string
  facility_id: string
  roles: string[]
}

export interface EvidenceItem {
  evidence_id: string
  evidence_type: string
  description: string
  observed_at: string
  source_reference: string
  value_snapshot: Record<string, string | number | boolean>
}

export interface MissingDataItem {
  item_type: string
  description: string
  impact: string
}

export interface RiskEventDTO {
  event_id: string
  organization_id: string
  facility_id: string
  patient_id: string
  encounter_id: string
  rule_id: string
  rule_version: string
  category: string
  severity: AlertSeverity
  priority: Priority
  status: RiskEventStatus
  score: number | null
  score_system: string
  title: string
  summary: string
  evidence: EvidenceItem[]
  missing_data: MissingDataItem[]
  created_at: string
  updated_at: string
  version: number
  allowed_actions?: string[]
}

export interface EventHistoryItemDTO {
  history_id: string
  event_id: string
  action: string
  from_status: string
  to_status: string
  actor_id: string
  created_at: string
  notes: string
}

export interface ClinicalTaskDTO {
  task_id: string
  event_id: string
  patient_id: string
  encounter_id: string
  task_type: string
  title: string
  description: string
  status: TaskStatus
  priority: Priority
  assigned_to: string | null
  assigned_role: string
  created_at: string
  due_at: string | null
  sla_minutes: number
  is_overdue: boolean
  sla_warning_level: string
}

export interface TaskStatusCountsDTO {
  total: number
  pending: number
  assigned: number
  in_progress: number
  completed: number
  overdue: number
  escalated: number
}

export interface NotificationDTO {
  notification_id: string
  event_id: string
  task_id: string | null
  patient_id: string
  title: string
  content: string
  severity: AlertSeverity
  is_read: boolean
  is_acknowledged: boolean
  created_at: string
}

export interface PatientRiskSummaryDTO {
  patient_id: string
  encounter_id: string
  facility_id: string
  ward: string
  bed: string
  name: string
  highest_severity: AlertSeverity
  highest_priority: Priority
  active_events_count: number
  latest_evaluation_time: string
  vital_signs_summary?: Record<string, string | number>
}

export interface MonitoringPatientCard {
  patient_id: string
  encounter_id: string
  patient_name: string
  bed_number: string
  ward_id: string
  department_id: string
  highest_severity: AlertSeverity
  risk_level: RiskLevel
  latest_score: number | null
  score_system: string
  trend: RiskTrend
  latest_clinical_time: string
  freshness: DataFreshness
  pending_tasks_count: number
  overdue_tasks_count: number
  active_event_count: number
}

export interface MonitoringSummaryDTO {
  organization_id: string
  facility_id: string
  generated_at: string
  total_patients_monitored: number
  high_risk_patients_count: number
  medium_risk_patients_count: number
  low_risk_patients_count: number
  unknown_risk_patients_count: number
  critical_events_count: number
  pending_tasks_count: number
  overdue_tasks_count: number
}

export interface MonitoringDashboardResponseDTO {
  summary: MonitoringSummaryDTO
  patient_cards: MonitoringPatientCard[]
}

export interface PermissionDTO {
  permission_id: string
  resource: string
  action: string
  codename: string
  description: string
}

export interface RoleDTO {
  role_id: string
  organization_id: string
  name: string
  display_name: string
  description: string
  permission_ids: string[]
  is_system: boolean
  created_at: string
  updated_at: string
}

export interface UserRoleDTO {
  assignment_id: string
  user_id: string
  organization_id: string
  role_id: string
  assigned_at: string
  assigned_by: string
}

export interface DataScopeDTO {
  scope_id: string
  user_id: string
  organization_id: string
  level: string
  facility_ids: string[]
  department_ids: string[]
  ward_ids: string[]
}

export interface AuditEventDTO {
  audit_id: string
  actor_id: string
  organization_id: string
  action: string
  resource: string
  resource_id: string
  before_state: string
  after_state: string
  changes: Record<string, string>
  correlation_id: string
  ip_address: string
  user_agent: string
  detail: string
  timestamp: string
}

export interface AuditListResponseDTO {
  items: AuditEventDTO[]
  total: number
  has_more: boolean
  next_cursor: string | null
}
export interface RrtTeamMemberDTO {
  actor_id: string
  name: string
  role: string
  department: string
}

export interface RrtCallDTO {
  call_id: string
  organization_id: string
  patient_id: string
  encounter_id: string
  event_id: string
  patient_name: string
  patient_age: number
  patient_gender: string
  bed_code: string
  dept_code: string
  dept_name: string
  trigger_type: string
  trigger_reason: string
  severity: string
  event_type: string
  status: string
  status_label: string
  version: number
  team_leader_id: string
  team_members: RrtTeamMemberDTO[]
  called_at: string
  accepted_at: string
  en_route_at: string
  on_scene_at: string
  intervention_at: string
  completed_at: string
  elapsed_seconds: number
  estimated_arrival_seconds: number
}

export interface RrtTimelineEntryDTO {
  entry_id: string
  status: string
  actor_id: string
  actor_name: string
  timestamp: string
  note: string
}

export interface RrtCallListResponse {
  calls: RrtCallDTO[]
  total_count: number
}

export interface RrtTimelineResponse {
  call_id: string
  entries: RrtTimelineEntryDTO[]
}

export interface RrtStatsDTO {
  active_count: number
  avg_response_time_seconds: number
  success_rate: number
}
