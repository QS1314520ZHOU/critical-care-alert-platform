<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  Users,
  AlertOctagon,
  AlertTriangle,
  Clock,
  Activity,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  RefreshCw
} from 'lucide-vue-next'
import { useMonitoringStore } from '../stores/monitoring'
import RiskBadge from '../components/common/RiskBadge.vue'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const store = useMonitoringStore()
const router = useRouter()

onMounted(async () => {
  await store.loadData()
})

function goToWorkbench(patientId: string) {
  router.push({ path: '/workbench', query: { patient_id: patientId } })
}
</script>

<template>
  <div class="monitoring-view">
    <!-- Top KPI Banner -->
    <div class="kpi-grid">
      <div class="kpi-card card">
        <div class="kpi-icon-box primary">
          <Users class="kpi-icon" />
        </div>
        <div class="kpi-info">
          <span class="kpi-label">全院在监患者</span>
          <span class="kpi-val">{{ store.summary?.total_patients_monitored || 0 }}</span>
        </div>
      </div>

      <div class="kpi-card card">
        <div class="kpi-icon-box critical">
          <AlertOctagon class="kpi-icon" />
        </div>
        <div class="kpi-info">
          <span class="kpi-label">极危重/高风险</span>
          <span class="kpi-val text-critical">{{ store.summary?.high_risk_patients_count || 0 }}</span>
        </div>
      </div>

      <div class="kpi-card card">
        <div class="kpi-icon-box warning">
          <AlertTriangle class="kpi-icon" />
        </div>
        <div class="kpi-info">
          <span class="kpi-label">中风险监护</span>
          <span class="kpi-val text-warning">{{ store.summary?.medium_risk_patients_count || 0 }}</span>
        </div>
      </div>

      <div class="kpi-card card">
        <div class="kpi-icon-box info">
          <Clock class="kpi-icon" />
        </div>
        <div class="kpi-info">
          <span class="kpi-label">超时待办任务</span>
          <span class="kpi-val text-high">{{ store.summary?.overdue_tasks_count || 0 }}</span>
        </div>
      </div>
    </div>

    <!-- Main Grid Section -->
    <div class="grid-section card">
      <div class="card-header">
        <div class="header-title-group">
          <Activity class="section-icon" />
          <h3>危重症患者床旁风险矩阵 ({{ store.patientCards.length }})</h3>
        </div>

        <div class="header-actions">
          <button
            class="btn btn-secondary btn-sm"
            @click="store.loadData()"
          >
            <RefreshCw
              class="btn-icon"
              :class="{ spinning: store.loading }"
            />
            刷新数据
          </button>
        </div>
      </div>

      <div class="grid-content">
        <LoadingState
          v-if="store.loading"
          text="正在获取大屏监控数据..."
        />
        <ErrorState
          v-else-if="store.errorMessage"
          :error="store.errorMessage"
          @retry="store.loadData"
        />
        <EmptyState
          v-else-if="store.patientCards.length === 0"
          title="当前无预警监护患者"
        />

        <div
          v-else
          class="cards-grid"
        >
          <div
            v-for="card in store.patientCards"
            :key="card.patient_id"
            class="patient-monitor-card"
            :class="[`border-${card.highest_severity}`]"
            @click="goToWorkbench(card.patient_id)"
          >
            <div class="card-header-bar">
              <span class="bed-badge">{{ card.bed_number }}</span>
              <span class="patient-title">{{ card.patient_name }}</span>
              <RiskBadge
                :severity="card.highest_severity"
                :pulse="card.highest_severity === 'critical'"
              />
            </div>

            <div class="score-row">
              <div class="score-item">
                <span class="score-label">{{ card.score_system || 'SOFA' }} 评分</span>
                <span class="score-val">{{ card.latest_score !== null ? card.latest_score : '--' }}</span>
              </div>
              <div class="trend-item">
                <span class="trend-label">恶化趋势</span>
                <span
                  v-if="card.trend === 'rising'"
                  class="trend-badge rising"
                >
                  <ArrowUpRight class="trend-icon" /> 上升恶化
                </span>
                <span
                  v-else-if="card.trend === 'falling'"
                  class="trend-badge falling"
                >
                  <ArrowDownRight class="trend-icon" /> 好转缓解
                </span>
                <span
                  v-else
                  class="trend-badge stable"
                >
                  <Minus class="trend-icon" /> 体征稳定
                </span>
              </div>
            </div>

            <div class="card-footer-bar">
              <span
                class="task-pill"
                :class="{ alert: card.overdue_tasks_count > 0 }"
              >
                待办任务: {{ card.pending_tasks_count }} (逾期 {{ card.overdue_tasks_count }})
              </span>
              <span class="freshness-tag">{{ card.freshness === 'fresh' ? '体征实时' : '延迟待更' }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.monitoring-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1.25rem;
}

.kpi-card {
  display: flex;
  align-items: center;
  gap: 1.25rem;
  padding: 1.25rem;
}

.kpi-icon-box {
  width: 3.25rem;
  height: 3.25rem;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
}

.kpi-icon-box.primary {
  background-color: var(--primary-100);
  color: var(--primary-700);
}

.kpi-icon-box.critical {
  background-color: var(--color-critical-bg);
  color: var(--color-critical);
}

.kpi-icon-box.warning {
  background-color: var(--color-warning-bg);
  color: var(--color-warning-text);
}

.kpi-icon-box.info {
  background-color: var(--color-high-bg);
  color: var(--color-high-text);
}

.kpi-icon {
  width: 1.75rem;
  height: 1.75rem;
}

.kpi-info {
  display: flex;
  flex-direction: column;
}

.kpi-label {
  font-size: 0.8125rem;
  color: var(--text-muted);
}

.kpi-val {
  font-size: 1.75rem;
  font-weight: 700;
  line-height: 1.2;
  font-family: var(--font-mono);
}

.text-critical { color: var(--color-critical); }
.text-warning { color: var(--color-warning-text); }
.text-high { color: var(--color-high); }

.grid-section {
  display: flex;
  flex-direction: column;
}

.header-title-group {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.section-icon {
  width: 1.25rem;
  height: 1.25rem;
  color: var(--primary-600);
}

.grid-content {
  padding: 1.25rem;
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 1.25rem;
}

.patient-monitor-card {
  background-color: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1.25rem;
  cursor: pointer;
  transition: all var(--transition-fast);
  box-shadow: var(--shadow-sm);
}

.patient-monitor-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

.border-critical {
  border-left: 4px solid var(--color-critical);
}

.border-high {
  border-left: 4px solid var(--color-high);
}

.border-warning {
  border-left: 4px solid var(--color-warning);
}

.border-info {
  border-left: 4px solid var(--color-info);
}

.border-ungraded {
  border-left: 4px solid var(--color-unknown);
}

.card-header-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1rem;
}

.bed-badge {
  font-weight: 700;
  font-family: var(--font-mono);
  background-color: var(--primary-600);
  color: #ffffff;
  padding: 0.2rem 0.6rem;
  border-radius: 4px;
  font-size: 0.875rem;
}

.patient-title {
  font-weight: 600;
  font-size: 1rem;
}

.score-row {
  display: flex;
  justify-content: space-between;
  background-color: var(--bg-subtle);
  padding: 0.75rem;
  border-radius: var(--radius-sm);
  margin-bottom: 0.75rem;
}

.score-item, .trend-item {
  display: flex;
  flex-direction: column;
}

.score-label, .trend-label {
  font-size: 0.6875rem;
  color: var(--text-muted);
}

.score-val {
  font-size: 1.25rem;
  font-weight: 700;
  font-family: var(--font-mono);
  color: var(--primary-700);
}

.trend-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  font-weight: 600;
}

.trend-badge.rising { color: var(--color-critical); }
.trend-badge.falling { color: var(--color-success); }
.trend-badge.stable { color: var(--text-secondary); }

.trend-icon {
  width: 14px;
  height: 14px;
}

.card-footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.75rem;
}

.task-pill {
  color: var(--text-secondary);
}

.task-pill.alert {
  color: var(--color-critical);
  font-weight: 600;
}

.freshness-tag {
  color: var(--text-muted);
}

.btn-sm {
  padding: 0.35rem 0.75rem;
  font-size: 0.8125rem;
}

.btn-icon {
  width: 14px;
  height: 14px;
}

.spinning {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
