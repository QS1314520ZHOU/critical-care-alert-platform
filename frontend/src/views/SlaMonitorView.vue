<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  Clock,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Bell,
  Timer
} from 'lucide-vue-next'
import { tasksApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const loading = ref(true)
const error = ref<string | null>(null)
const overdueTasks = ref<any[]>([])
const dueSoonTasks = ref([] as any[])
const overdueCount = ref(0)
const dueSoonCount = ref(0)

const priorityColors: Record<string, string> = {
  P0: '#ef4444',
  P1: '#f97316',
  P2: '#f59e0b',
  P3: '#6b7280'
}

async function loadSlaStatus() {
  loading.value = true
  error.value = null
  try {
    const data = await tasksApi.getSlaStatus()
    overdueCount.value = data.overdue_count
    dueSoonCount.value = data.due_soon_count
    overdueTasks.value = data.overdue_tasks || []
    dueSoonTasks.value = data.due_soon_tasks || []
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

function formatSeconds(seconds: number): string {
  if (!seconds || seconds < 0) return '已超时'
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  if (h > 0) return `${h}小时${m}分`
  return `${m}分钟`
}

onMounted(loadSlaStatus)
</script>

<template>
  <div class="sla-view">
    <header class="page-header">
      <div class="header-left">
        <Timer class="header-icon" />
        <div>
          <h1 class="page-title">任务 SLA 监控</h1>
          <p class="page-subtitle">超时检测 · 即将超时预警 · 通知追踪</p>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-outline" @click="loadSlaStatus">
          <RefreshCw class="btn-icon" /> 刷新
        </button>
      </div>
    </header>

    <!-- Stats -->
    <div class="stats-row">
      <div class="stat-card stat-overdue">
        <div class="stat-icon"><AlertTriangle /></div>
        <div>
          <div class="stat-value">{{ overdueCount }}</div>
          <div class="stat-label">已超时任务</div>
        </div>
      </div>
      <div class="stat-card stat-due-soon">
        <div class="stat-icon"><Clock /></div>
        <div>
          <div class="stat-value">{{ dueSoonCount }}</div>
          <div class="stat-label">即将超时</div>
        </div>
      </div>
      <div class="stat-card stat-normal">
        <div class="stat-icon"><CheckCircle2 /></div>
        <div>
          <div class="stat-value">{{ overdueCount + dueSoonCount === 0 ? '正常' : overdueCount + dueSoonCount }}</div>
          <div class="stat-label">{{ overdueCount + dueSoonCount === 0 ? '所有任务正常' : '需关注任务' }}</div>
        </div>
      </div>
    </div>

    <LoadingState v-if="loading" text="检查 SLA 状态..." />
    <ErrorState v-else-if="error" :message="error" @retry="loadSlaStatus" />
    <EmptyState v-else-if="overdueTasks.length === 0 && dueSoonTasks.length === 0" text="所有任务 SLA 正常，无需关注" />

    <template v-else>
      <!-- Overdue Tasks -->
      <section v-if="overdueTasks.length > 0" class="section">
        <h2 class="section-title">
          <AlertTriangle class="section-icon overdue-icon" />
          已超时任务 ({{ overdueTasks.length }})
        </h2>
        <div class="task-table">
          <div class="table-header">
            <span class="col-task">任务</span>
            <span class="col-type">类型</span>
            <span class="col-priority">优先级</span>
            <span class="col-event">关联事件</span>
            <span class="col-status">状态</span>
          </div>
          <div v-for="task in overdueTasks" :key="task.task_id" class="table-row overdue-row">
            <span class="col-task">{{ task.task_id.slice(0, 8) }}...</span>
            <span class="col-type">{{ task.task_type }}</span>
            <span class="col-priority">
              <span class="priority-badge" :style="{ backgroundColor: priorityColors[task.priority] || '#6b7280' }">
                {{ task.priority }}
              </span>
            </span>
            <span class="col-event">{{ task.event_id.slice(0, 8) }}...</span>
            <span class="col-status">
              <span class="status-badge overdue">已超时</span>
            </span>
          </div>
        </div>
      </section>

      <!-- Due Soon Tasks -->
      <section v-if="dueSoonTasks.length > 0" class="section">
        <h2 class="section-title">
          <Clock class="section-icon due-soon-icon" />
          即将超时 ({{ dueSoonTasks.length }})
        </h2>
        <div class="task-table">
          <div class="table-header">
            <span class="col-task">任务</span>
            <span class="col-type">类型</span>
            <span class="col-priority">优先级</span>
            <span class="col-remaining">剩余时间</span>
            <span class="col-status">状态</span>
          </div>
          <div v-for="task in dueSoonTasks" :key="task.task_id" class="table-row due-soon-row">
            <span class="col-task">{{ task.task_id.slice(0, 8) }}...</span>
            <span class="col-type">{{ task.task_type }}</span>
            <span class="col-priority">
              <span class="priority-badge" :style="{ backgroundColor: priorityColors[task.priority] || '#6b7280' }">
                {{ task.priority }}
              </span>
            </span>
            <span class="col-remaining">{{ formatSeconds(task.remaining_seconds) }}</span>
            <span class="col-status">
              <span class="status-badge due-soon">即将超时</span>
            </span>
          </div>
        </div>
      </section>

      <!-- Info -->
      <div class="info-box">
        <Bell class="info-icon" />
        <div>
          <strong>SLA 通知策略</strong>
          <p>即将超时时自动发送 TASK_DUE_SOON 通知；超时后自动标记 OVERDUE 并发送 TASK_OVERDUE 通知。</p>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.sla-view {
  padding: 1.5rem 2rem;
  max-width: 1200px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1.5rem;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.header-icon {
  width: 2rem;
  height: 2rem;
  color: var(--color-warning);
}

.page-title {
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--text-primary);
  margin: 0;
}

.page-subtitle {
  font-size: 0.875rem;
  color: var(--text-muted);
  margin: 0.25rem 0 0;
}

.header-actions { display: flex; gap: 0.5rem; }

.btn {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0.5rem 1rem;
  border-radius: var(--radius-sm);
  font-size: 0.875rem;
  font-weight: 500;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.15s;
}

.btn-icon { width: 1rem; height: 1rem; }

.btn-outline {
  background: transparent;
  color: var(--text-primary);
  border-color: var(--border-color);
}

.btn-outline:hover { background: var(--bg-hover); }

/* Stats */
.stats-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.stat-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1rem 1.25rem;
  display: flex;
  align-items: center;
  gap: 1rem;
}

.stat-icon {
  width: 2.5rem;
  height: 2.5rem;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-overdue .stat-icon { background: #fef2f2; color: #ef4444; }
.stat-due-soon .stat-icon { background: #fffbeb; color: #f59e0b; }
.stat-normal .stat-icon { background: #f0fdf4; color: #22c55e; }

.stat-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: var(--text-primary);
}

.stat-label {
  font-size: 0.8125rem;
  color: var(--text-muted);
}

/* Sections */
.section {
  margin-bottom: 2rem;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 1.125rem;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0 0 1rem;
}

.section-icon { width: 1.25rem; height: 1.25rem; }
.overdue-icon { color: #ef4444; }
.due-soon-icon { color: #f59e0b; }

/* Table */
.task-table {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  overflow: hidden;
}

.table-header {
  display: grid;
  grid-template-columns: 2fr 1.5fr 1fr 2fr 1fr;
  gap: 1rem;
  padding: 0.75rem 1rem;
  background: var(--bg);
  border-bottom: 1px solid var(--border-color);
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.table-row {
  display: grid;
  grid-template-columns: 2fr 1.5fr 1fr 2fr 1fr;
  gap: 1rem;
  padding: 0.75rem 1rem;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  font-size: 0.875rem;
  color: var(--text-primary);
  align-items: center;
}

.table-row:hover { background: var(--bg-hover); }
.overdue-row { border-left: 3px solid #ef4444; }
.due-soon-row { border-left: 3px solid #f59e0b; }

.priority-badge {
  display: inline-block;
  padding: 0.125rem 0.5rem;
  border-radius: var(--radius-full);
  color: #fff;
  font-size: 0.6875rem;
  font-weight: 700;
}

.status-badge {
  display: inline-block;
  padding: 0.125rem 0.5rem;
  border-radius: var(--radius-full);
  font-size: 0.75rem;
  font-weight: 600;
}

.status-badge.overdue { background: #fef2f2; color: #ef4444; }
.status-badge.due-soon { background: #fffbeb; color: #f59e0b; }

/* Info Box */
.info-box {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 1rem 1.25rem;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  margin-top: 1rem;
}

.info-icon {
  width: 1.25rem;
  height: 1.25rem;
  color: var(--primary-500);
  flex-shrink: 0;
  margin-top: 0.125rem;
}

.info-box p {
  font-size: 0.8125rem;
  color: var(--text-secondary);
  margin: 0.25rem 0 0;
}
</style>
