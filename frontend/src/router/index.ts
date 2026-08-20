import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import WorkbenchView from '../views/WorkbenchView.vue'
import MonitoringDashboardView from '../views/MonitoringDashboardView.vue'
import ClinicalTaskCenterView from '../views/ClinicalTaskCenterView.vue'
import NotificationCenterView from '../views/NotificationCenterView.vue'
import PatientMonitorView from '../views/PatientMonitorView.vue'
import UserRoleMgmtView from '../views/UserRoleMgmtView.vue'
import AuditLogView from '../views/AuditLogView.vue'
import ClosedLoopView from '../views/ClosedLoopView.vue'
import RrtMetView from '../views/RrtMetView.vue'
import SlaMonitorView from '../views/SlaMonitorView.vue'
import RuleConfigView from '../views/RuleConfigView.vue'
import GoldStandardView from '../views/GoldStandardView.vue'
import ConsultationView from '../views/ConsultationView.vue'
import IcuTransferView from '../views/IcuTransferView.vue'
import IcuBedPoolView from '../views/IcuBedPoolView.vue'
import TransferAssessmentView from '../views/TransferAssessmentView.vue'
import RescueRecordView from '../views/RescueRecordView.vue'
import EmergencyCartView from '../views/EmergencyCartView.vue'
import NursingView from '../views/NursingView.vue'
import PerioperativeView from '../views/PerioperativeView.vue'
import TeleIcuView from '../views/TeleIcuView.vue'
import PrehospitalView from '../views/PrehospitalView.vue'
import CriticalLabView from '../views/CriticalLabView.vue'
import DataSourceView from '../views/DataSourceView.vue'
import MappingView from '../views/MappingView.vue'
import DeadLetterView from '../views/DeadLetterView.vue'
import DataQualityView from '../views/DataQualityView.vue'
import TdmView from '../views/TdmView.vue'
import EvidenceView from '../views/EvidenceView.vue'
import InfectionView from '../views/InfectionView.vue'
import PrognosisView from '../views/PrognosisView.vue'
import DigitalTwinView from '../views/DigitalTwinView.vue'
import InsuranceView from '../views/InsuranceView.vue'
import ResearchView from '../views/ResearchView.vue'
import ManagementDashboardView from '../views/ManagementDashboardView.vue'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/workbench'
  },
  {
    path: '/workbench',
    name: 'workbench',
    component: WorkbenchView,
    meta: { title: '临床预警工作台' }
  },
  {
    path: '/monitoring',
    name: 'monitoring',
    component: MonitoringDashboardView,
    meta: { title: '全院监测大屏' }
  },
  {
    path: '/tasks',
    name: 'tasks',
    component: ClinicalTaskCenterView,
    meta: { title: '临床任务中心' }
  },
  {
    path: '/notifications',
    name: 'notifications',
    component: NotificationCenterView,
    meta: { title: '通知中心' }
  },
  {
    path: '/patients',
    name: 'patients',
    component: PatientMonitorView,
    meta: { title: '床旁患者视图' }
  },
  {
    path: '/user-roles',
    name: 'user-roles',
    component: UserRoleMgmtView,
    meta: { title: '用户与权限管理' }
  },
  {
    path: '/audit',
    name: 'audit',
    component: AuditLogView,
    meta: { title: '系统审计日志' }
  },
  {
    path: '/closed-loop',
    name: 'closed-loop',
    component: ClosedLoopView,
    meta: { title: '闭环控制仿真' }
  },
  {
    path: '/rrt',
    name: 'rrt',
    component: RrtMetView,
    meta: { title: 'RRT/MET 快速反应' }
  },
  {
    path: '/sla-monitor',
    name: 'sla-monitor',
    component: SlaMonitorView,
    meta: { title: '任务 SLA 监控' }
  },
  {
    path: '/rule-config',
    name: 'rule-config',
    component: RuleConfigView,
    meta: { title: '评分规则配置' }
  },
  {
    path: '/gold-standard',
    name: 'gold-standard',
    component: GoldStandardView,
    meta: { title: '金标准病例' }
  },
  {
    path: '/consultation',
    name: 'consultation',
    component: ConsultationView,
    meta: { title: '危急会诊' }
  },
  {
    path: '/icu-transfer',
    name: 'icu-transfer',
    component: IcuTransferView,
    meta: { title: 'ICU 转入协同' }
  },
  {
    path: '/icu-beds',
    name: 'icu-beds',
    component: IcuBedPoolView,
    meta: { title: 'ICU 床位池' }
  },
  {
    path: '/transfer-assessment',
    name: 'transfer-assessment',
    component: TransferAssessmentView,
    meta: { title: '转运评估' }
  },
  {
    path: '/rescue-record',
    name: 'rescue-record',
    component: RescueRecordView,
    meta: { title: '抢救记录' }
  },
  {
    path: '/emergency-cart',
    name: 'emergency-cart',
    component: EmergencyCartView,
    meta: { title: '抢救车管理' }
  },
  // --- New M6: Nursing, Perioperative, Tele-ICU, Prehospital, Critical Lab ---
  {
    path: '/nursing',
    name: 'nursing',
    component: NursingView,
    meta: { title: '护理评估' }
  },
  {
    path: '/perioperative',
    name: 'perioperative',
    component: PerioperativeView,
    meta: { title: '围术期管理' }
  },
  {
    path: '/tele-icu',
    name: 'tele-icu',
    component: TeleIcuView,
    meta: { title: 'Tele-ICU 远程会诊' }
  },
  {
    path: '/prehospital',
    name: 'prehospital',
    component: PrehospitalView,
    meta: { title: '院前急救' }
  },
  {
    path: '/critical-labs',
    name: 'critical-labs',
    component: CriticalLabView,
    meta: { title: '检验危急值' }
  },
  // --- New M7: Data Sources, Mapping, Dead Letters, Data Quality ---
  {
    path: '/data-sources',
    name: 'data-sources',
    component: DataSourceView,
    meta: { title: '数据源管理' }
  },
  {
    path: '/mappings',
    name: 'mappings',
    component: MappingView,
    meta: { title: '编码映射' }
  },
  {
    path: '/dead-letters',
    name: 'dead-letters',
    component: DeadLetterView,
    meta: { title: '死信队列' }
  },
  {
    path: '/data-quality',
    name: 'data-quality',
    component: DataQualityView,
    meta: { title: '数据质量监控' }
  },
  // --- New M11: TDM, Evidence, Infection, Prognosis ---
  {
    path: '/tdm',
    name: 'tdm',
    component: TdmView,
    meta: { title: '治疗药物监测' }
  },
  {
    path: '/evidence',
    name: 'evidence',
    component: EvidenceView,
    meta: { title: '循证与科研支持' }
  },
  {
    path: '/infection',
    name: 'infection',
    component: InfectionView,
    meta: { title: '医院感染监测' }
  },
  {
    path: '/prognosis',
    name: 'prognosis',
    component: PrognosisView,
    meta: { title: '预后分析与随访' }
  },
  // --- New M12: Digital Twin, Insurance ---
  {
    path: '/digital-twin',
    name: 'digital-twin',
    component: DigitalTwinView,
    meta: { title: '数字孪生仿真' }
  },
  {
    path: '/insurance',
    name: 'insurance',
    component: InsuranceView,
    meta: { title: '医保与费用联动' }
  },
  // --- New M11: Research ---
  {
    path: '/research',
    name: 'research',
    component: ResearchView,
    meta: { title: '科研课题管理' }
  },
  // --- New M10: Management Dashboard ---
  {
    path: '/management-dashboard',
    name: 'management-dashboard',
    component: ManagementDashboardView,
    meta: { title: '管理驾驶舱' }
  }
]

export const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, _from, next) => {
  if (to.meta.title) {
    document.title = `${to.meta.title} - 全院危重症早期预警与临床协同平台`
  }
  next()
})
