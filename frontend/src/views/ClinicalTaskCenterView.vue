<script setup lang="ts">
import { onMounted, computed, ref } from 'vue'
import {
  CheckCircle,
  Play,
  UserPlus,
  Clock
} from 'lucide-vue-next'
import { useTaskStore } from '../stores/tasks'
import { useAuthStore } from '../stores/auth'
import RiskBadge from '../components/common/RiskBadge.vue'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const store = useTaskStore()
const authStore = useAuthStore()

const completeModal = ref({
  visible: false,
  taskId: '',
  notes: ''
})

onMounted(async () => {
  await store.loadTasks()
})

const displayTasks = computed(() => {
  if (store.activeTab === 'my') return store.myTasks
  if (store.activeTab === 'available') return store.availableTasks
  return store.allTasks
})

async function claimTask(taskId: string) {
  await store.assignTask(taskId, authStore.actorId)
}

async function startTask(taskId: string) {
  await store.startTask(taskId)
}

function openCompleteModal(taskId: string) {
  completeModal.value.taskId = taskId
  completeModal.value.notes = ''
  completeModal.value.visible = true
}

async function submitComplete() {
  if (!completeModal.value.taskId) return
  await store.completeTask(completeModal.value.taskId, completeModal.value.notes)
  completeModal.value.visible = false
}
</script>

<template>
  <div class="task-center-view">
    <!-- Header Status Summary -->
    <div class="summary-cards">
      <div class="stat-card card">
        <span class="stat-num">{{ store.statusCounts.total }}</span>
        <span class="stat-title">总任务数</span>
      </div>
      <div class="stat-card card">
        <span class="stat-num text-warning">{{ store.statusCounts.pending }}</span>
        <span class="stat-title">待认领 / 分配</span>
      </div>
      <div class="stat-card card">
        <span class="stat-num text-primary">{{ store.statusCounts.in_progress }}</span>
        <span class="stat-title">执行中</span>
      </div>
      <div class="stat-card card">
        <span class="stat-num text-critical">{{ store.statusCounts.overdue }}</span>
        <span class="stat-title">SLA 逾期任务</span>
      </div>
    </div>

    <!-- Main Tasks Table Card -->
    <div class="tasks-table-card card">
      <div class="card-header">
        <!-- Tabs -->
        <div class="tab-group">
          <button
            class="tab-btn"
            :class="{ active: store.activeTab === 'my' }"
            @click="store.activeTab = 'my'"
          >
            我的待办 ({{ store.myTasks.length }})
          </button>
          <button
            class="tab-btn"
            :class="{ active: store.activeTab === 'available' }"
            @click="store.activeTab = 'available'"
          >
            科室公共池 ({{ store.availableTasks.length }})
          </button>
          <button
            class="tab-btn"
            :class="{ active: store.activeTab === 'all' }"
            @click="store.activeTab = 'all'"
          >
            全部任务 ({{ store.allTasks.length }})
          </button>
        </div>
      </div>

      <div class="table-container">
        <LoadingState
          v-if="store.loading"
          text="正在加载任务列表..."
        />
        <ErrorState
          v-else-if="store.errorMessage"
          :error="store.errorMessage"
          @retry="store.loadTasks"
        />
        <EmptyState
          v-else-if="displayTasks.length === 0"
          title="当前无待处理任务"
        />

        <table
          v-else
          class="data-table"
        >
          <thead>
            <tr>
              <th>优先级</th>
              <th>患者/床号</th>
              <th>任务类型 / 标题</th>
              <th>责任角色</th>
              <th>分配状态</th>
              <th>SLA 倒计时</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="task in displayTasks"
              :key="task.task_id"
            >
              <td>
                <RiskBadge :priority="task.priority" />
              </td>
              <td>
                <div class="patient-cell">
                  <span class="patient-id">{{ task.patient_id }}</span>
                </div>
              </td>
              <td>
                <div class="task-title-cell">
                  <span class="title-text">{{ task.title }}</span>
                  <span class="desc-text">{{ task.description }}</span>
                </div>
              </td>
              <td>
                <span class="role-badge">{{ task.assigned_role }}</span>
              </td>
              <td>
                <span
                  class="status-pill"
                  :class="task.status"
                >{{ task.status }}</span>
              </td>
              <td>
                <div
                  class="sla-cell"
                  :class="{ overdue: task.is_overdue }"
                >
                  <Clock class="sla-icon" />
                  <span>{{ task.is_overdue ? '已超时' : `${task.sla_minutes} 分钟` }}</span>
                </div>
              </td>
              <td>
                <div class="action-btn-group">
                  <button
                    v-if="!task.assigned_to"
                    class="btn btn-primary btn-xs"
                    @click="claimTask(task.task_id)"
                  >
                    <UserPlus class="btn-icon-xs" /> 认领
                  </button>
                  <button
                    v-if="task.status === 'assigned'"
                    class="btn btn-secondary btn-xs"
                    @click="startTask(task.task_id)"
                  >
                    <Play class="btn-icon-xs" /> 开始
                  </button>
                  <button
                    v-if="task.status === 'in_progress'"
                    class="btn btn-primary btn-xs"
                    @click="openCompleteModal(task.task_id)"
                  >
                    <CheckCircle class="btn-icon-xs" /> 完成
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Complete Task Modal -->
    <div
      v-if="completeModal.visible"
      class="modal-overlay"
    >
      <div class="modal-card">
        <div class="modal-header">
          <h3>完成临床任务</h3>
        </div>
        <div class="modal-body">
          <label class="form-label">完成处置批注:</label>
          <textarea
            v-model="completeModal.notes"
            class="form-input"
            rows="3"
            placeholder="请输入任务执行情况及效果记录..."
          />
        </div>
        <div class="modal-footer">
          <button
            class="btn btn-secondary"
            @click="completeModal.visible = false"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            @click="submitComplete"
          >
            确认完成
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.task-center-view {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.summary-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 1.25rem;
}

.stat-card {
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.stat-num {
  font-size: 1.75rem;
  font-weight: 700;
  font-family: var(--font-mono);
}

.stat-title {
  font-size: 0.8125rem;
  color: var(--text-muted);
}

.text-warning { color: var(--color-warning-text); }
.text-primary { color: var(--primary-600); }
.text-critical { color: var(--color-critical); }

.tab-group {
  display: flex;
  gap: 0.5rem;
}

.tab-btn {
  background: none;
  border: none;
  padding: 0.5rem 1rem;
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text-secondary);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.tab-btn:hover {
  background-color: var(--bg-subtle);
  color: var(--text-primary);
}

.tab-btn.active {
  background-color: var(--primary-50);
  color: var(--primary-700);
  font-weight: 600;
}

.table-container {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  font-size: 0.875rem;
}

.data-table th {
  background-color: var(--bg-subtle);
  padding: 0.75rem 1rem;
  font-weight: 600;
  color: var(--text-muted);
  font-size: 0.75rem;
  border-bottom: 1px solid var(--border-color);
}

.data-table td {
  padding: 0.875rem 1rem;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
}

.task-title-cell {
  display: flex;
  flex-direction: column;
}

.title-text {
  font-weight: 600;
  color: var(--text-primary);
}

.desc-text {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.role-badge {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  padding: 0.2rem 0.5rem;
  border-radius: 4px;
  font-size: 0.75rem;
}

.status-pill {
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-full);
  font-size: 0.75rem;
  font-weight: 600;
}

.status-pill.pending { background-color: var(--color-warning-bg); color: var(--color-warning-text); }
.status-pill.assigned { background-color: var(--primary-50); color: var(--primary-700); }
.status-pill.in_progress { background-color: var(--color-info-bg); color: var(--color-info-text); }
.status-pill.completed { background-color: var(--color-success-bg); color: var(--color-success-text); }

.sla-cell {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.8125rem;
  color: var(--text-secondary);
}

.sla-cell.overdue {
  color: var(--color-critical);
  font-weight: 700;
}

.sla-icon {
  width: 14px;
  height: 14px;
}

.action-btn-group {
  display: flex;
  gap: 0.5rem;
}

.btn-xs {
  padding: 0.25rem 0.5rem;
  font-size: 0.75rem;
}

.btn-icon-xs {
  width: 12px;
  height: 12px;
}

.modal-overlay {
  position: fixed;
  inset: 0;
  background-color: rgba(15, 23, 42, 0.6);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 999;
}

.modal-card {
  background-color: var(--bg-card);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-color);
  max-width: 28rem;
  width: 90%;
  overflow: hidden;
}

.modal-header {
  padding: 1.25rem;
  border-bottom: 1px solid var(--border-color);
}

.modal-body {
  padding: 1.25rem;
}

.modal-footer {
  padding: 1rem 1.25rem;
  background-color: var(--bg-subtle);
  border-top: 1px solid var(--border-color);
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}
</style>
