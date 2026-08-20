<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Activity,
  LayoutDashboard,
  ClipboardList,
  Bell,
  BedDouble,
  ShieldCheck,
  FileText,
  Cpu,
  Database,
  Sliders,
  Phone,
  Timer,
  FlaskConical,
  HeartPulse,
  Stethoscope,
  Ambulance,
  TestTube2,
    BrainCircuit,
  TrendingUp,
  Building2,
  Microscope,
  Pill,
  ShieldAlert,
  BarChart3,
  Search
} from 'lucide-vue-next'
import { useNotificationStore } from '../../stores/notifications'

const route = useRoute()
const router = useRouter()
const notificationStore = useNotificationStore()

interface MenuItem {
  name: string
  path: string
  icon: typeof import('lucide-vue-next')['Activity']
  badge?: { value: number }
  isSimulation?: boolean
}

const menuGroups: { title: string; items: MenuItem[] }[] = [
  {
    title: '临床预警与协同',
    items: [
      { name: '工作台', path: '/workbench', icon: Activity },
      { name: '全院监测大屏', path: '/monitoring', icon: LayoutDashboard },
      {
        name: '通知中心',
        path: '/notifications',
        icon: Bell,
        badge: computed(() => notificationStore.unreadCount)
      },
      { name: '床旁患者视图', path: '/patients', icon: BedDouble },
      { name: '临床任务中心', path: '/tasks', icon: ClipboardList },
      { name: '任务 SLA 监控', path: '/sla-monitor', icon: Timer },
      { name: 'RRT/MET 快速反应', path: '/rrt', icon: Phone },
      { name: '危急会诊', path: '/consultation', icon: FileText },
      { name: 'ICU 转入协同', path: '/icu-transfer', icon: Activity },
      { name: 'ICU 床位池', path: '/icu-beds', icon: BedDouble },
      { name: '转运评估', path: '/transfer-assessment', icon: Ambulance },
      { name: '抢救记录', path: '/rescue-record', icon: HeartPulse },
      { name: '抢救车管理', path: '/emergency-cart', icon: ClipboardList }
    ]
  },
  {
    title: '临床专科',
    items: [
      { name: '护理评估', path: '/nursing', icon: Stethoscope },
      { name: '检验危急值', path: '/critical-labs', icon: TestTube2 },
      { name: '围术期管理', path: '/perioperative', icon: ClipboardList },
      { name: 'Tele-ICU 远程会诊', path: '/tele-icu', icon: Phone },
      { name: '院前急救', path: '/prehospital', icon: Ambulance },
      { name: '治疗药物监测(TDM)', path: '/tdm', icon: Pill },
      { name: '医院感染监测', path: '/infection', icon: ShieldAlert },
      { name: '预后分析与随访', path: '/prognosis', icon: TrendingUp }
    ]
  },
  {
    title: '数据与治理',
    items: [
      { name: '数据源管理', path: '/data-sources', icon: Database },
      { name: '编码映射', path: '/mappings', icon: Sliders },
      { name: '数据质量监控', path: '/data-quality', icon: Search },
      { name: '死信队列', path: '/dead-letters', icon: FileText },
      { name: '评分规则配置', path: '/rule-config', icon: Sliders },
      { name: '金标准病例', path: '/gold-standard', icon: FlaskConical },
    ]
  },
  {
    title: 'AI 与科研',
    items: [
      { name: '循证与科研支持', path: '/evidence', icon: Microscope },
      { name: '科研课题管理', path: '/research', icon: FlaskConical }
    ]
  },
  {
    title: '平台管理',
    items: [
      { name: '管理驾驶舱', path: '/management-dashboard', icon: BarChart3 },
      { name: '用户与权限管理', path: '/user-roles', icon: ShieldCheck },
      { name: '系统审计日志', path: '/audit', icon: FileText },
      { name: '医保与费用联动', path: '/insurance', icon: Building2 }
    ]
  },
  {
    title: '仿真与扩展',
    items: [
      { name: '闭环控制仿真', path: '/closed-loop', icon: Cpu, isSimulation: true },
      { name: '数字孪生仿真', path: '/digital-twin', icon: BrainCircuit, isSimulation: true }
    ]
  }
]

function navigate(path: string) {
  router.push(path)
}
</script>

<template>
  <aside class="app-sidebar">
    <div class="sidebar-brand">
      <div class="brand-logo">
        <Activity class="brand-icon" />
      </div>
      <div class="brand-text">
        <h2 class="brand-title">
          CCERRP
        </h2>
        <span class="brand-subtitle">全院危重症早期预警平台</span>
      </div>
    </div>

    <div class="sidebar-menu">
      <div
        v-for="(group, gIdx) in menuGroups"
        :key="gIdx"
        class="menu-group"
      >
        <h4 class="group-title">
          {{ group.title }}
        </h4>
        <ul class="nav-list">
          <li
            v-for="item in group.items"
            :key="item.path + item.name"
            class="nav-item"
            :class="{ active: route.path === item.path }"
            @click="navigate(item.path)"
          >
            <component
              :is="item.icon"
              class="nav-icon"
            />
            <span class="nav-label">{{ item.name }}</span>
            <span
              v-if="item.isSimulation"
              class="sim-badge"
            >仿真</span>
            <span
              v-if="item.badge && item.badge.value > 0"
              class="count-badge"
            >
              {{ item.badge.value }}
            </span>
          </li>
        </ul>
      </div>
    </div>

    <div class="sidebar-footer">
      <div class="system-status">
        <span class="status-indicator live" />
        <span class="status-text">系统运行正常 · M0-M14 已实现</span>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.app-sidebar {
  width: 260px;
  height: 100vh;
  background-color: var(--bg-sidebar);
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
  user-select: none;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 0.875rem;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.brand-logo {
  width: 2.25rem;
  height: 2.25rem;
  background: linear-gradient(135deg, var(--primary-500), var(--primary-700));
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #ffffff;
  box-shadow: 0 2px 8px rgba(45, 133, 255, 0.4);
}

.brand-icon {
  width: 1.25rem;
  height: 1.25rem;
}

.brand-title {
  font-size: 1.125rem;
  font-weight: 700;
  color: #ffffff;
  letter-spacing: -0.025em;
  line-height: 1.2;
}

.brand-subtitle {
  font-size: 0.6875rem;
  color: var(--text-sidebar-muted);
}

.sidebar-menu {
  flex: 1;
  overflow-y: auto;
  padding: 0.75rem 0.875rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.group-title {
  font-size: 0.625rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-sidebar-muted);
  padding: 0 0.75rem 0.375rem;
  font-weight: 600;
}

.nav-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  padding: 0.5rem 0.75rem;
  border-radius: var(--radius-sm);
  color: var(--text-sidebar);
  font-size: 0.8125rem;
  font-weight: 500;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.nav-item:hover {
  background-color: var(--bg-sidebar-hover);
  color: #ffffff;
}

.nav-item.active {
  background-color: var(--bg-sidebar-active);
  color: #ffffff;
  font-weight: 600;
}

.nav-icon {
  width: 1rem;
  height: 1rem;
  flex-shrink: 0;
}

.nav-label {
  flex: 1;
}

.count-badge {
  background-color: var(--color-critical);
  color: #ffffff;
  font-size: 0.625rem;
  font-weight: 700;
  padding: 0.1rem 0.35rem;
  border-radius: var(--radius-full);
}

.sim-badge {
  background-color: rgba(234, 179, 8, 0.2);
  color: #fde047;
  border: 1px solid rgba(234, 179, 8, 0.4);
  font-size: 0.5625rem;
  padding: 0.05rem 0.3rem;
  border-radius: var(--radius-sm);
}

.sidebar-footer {
  padding: 0.75rem 1.25rem;
  border-top: 1px solid rgba(255, 255, 255, 0.06);
}

.system-status {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.status-indicator {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.status-indicator.live {
  background-color: var(--color-success);
  box-shadow: 0 0 6px var(--color-success);
}

.status-text {
  font-size: 0.625rem;
  color: var(--text-sidebar-muted);
}
</style>