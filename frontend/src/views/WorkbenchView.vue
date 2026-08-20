<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  CheckCircle2,
  Clock,
  AlertTriangle,
  Play,
  FileCheck,
  Search,
  RefreshCw,
  Layers,
  History
} from 'lucide-vue-next'
import { useWorkbenchStore } from '../stores/workbench'
import PatientContextHeader from '../components/common/PatientContextHeader.vue'
import RiskBadge from '../components/common/RiskBadge.vue'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'
import ConflictDialog from '../components/common/ConflictDialog.vue'

const store = useWorkbenchStore()

// Action Dialogs
const actionModal = ref<{
  visible: boolean
  action: 'acknowledge' | 'start_assessment' | 'record_action' | 'schedule_review' | 'resolve' | 'dismiss_false_positive' | 'cancel_data_error' | 'reopen' | 'escalate'
  title: string
  note: string
  actionType: string
  actionDesc: string
  reviewMinutes: number
  resolveReason: string
}>({
  visible: false,
  action: 'acknowledge',
  title: '',
  note: '',
  actionType: 'medication_adjustment',
  actionDesc: '',
  reviewMinutes: 30,
  resolveReason: '病情好转稳定'
})

const conflictDialogVisible = ref(false)

onMounted(async () => {
  await store.fetchPatients()
  await store.fetchEvents()
})

function openActionModal(action: 'acknowledge' | 'start_assessment' | 'record_action' | 'schedule_review' | 'resolve' | 'dismiss_false_positive' | 'cancel_data_error' | 'reopen' | 'escalate') {
  actionModal.value.action = action
  actionModal.value.note = ''
  actionModal.value.actionDesc = ''
  if (action === 'acknowledge') {
    actionModal.value.title = '签收预警事件'
  } else if (action === 'start_assessment') {
    actionModal.value.title = '开始临床评估'
  } else if (action === 'record_action') {
    actionModal.value.title = '记录临床干预措施'
  } else if (action === 'schedule_review') {
    actionModal.value.title = '安排复核时间'
  } else if (action === 'resolve') {
    actionModal.value.title = '解除警报'
  } else if (action === 'dismiss_false_positive') {
    actionModal.value.title = '标记假阳性'
  } else if (action === 'cancel_data_error') {
    actionModal.value.title = '数据错误取消'
  } else if (action === 'reopen') {
    actionModal.value.title = '重新打开事件'
  } else if (action === 'escalate') {
    actionModal.value.title = '升级优先级'
  }
  actionModal.value.visible = true
}

async function submitAction() {
  if (!store.selectedEvent) return
  const eventId = store.selectedEvent.event_id
  let success = false

  if (actionModal.value.action === 'acknowledge') {
    success = await store.acknowledgeEvent(eventId, actionModal.value.note)
  } else if (actionModal.value.action === 'start_assessment') {
    success = await store.startAssessment(eventId, actionModal.value.note)
  } else if (actionModal.value.action === 'record_action') {
    success = await store.recordAction(
      eventId,
      actionModal.value.actionType,
      actionModal.value.actionDesc || '执行对症处置',
      [],
      actionModal.value.note
    )
  } else if (actionModal.value.action === 'schedule_review') {
    success = await store.scheduleReview(eventId, actionModal.value.reviewMinutes, actionModal.value.note)
  } else if (actionModal.value.action === 'resolve') {
    success = await store.resolveEvent(eventId, actionModal.value.resolveReason, actionModal.value.note)
  } else if (actionModal.value.action === 'dismiss_false_positive') {
    success = await store.dismissEvent(eventId, actionModal.value.note || '确认假阳性')
  } else if (actionModal.value.action === 'cancel_data_error') {
    success = await store.cancelEvent(eventId, actionModal.value.note || '数据源错误')
  } else if (actionModal.value.action === 'reopen') {
    success = await store.reopenEvent(eventId, actionModal.value.note || '病情反复需要重新评估')
  } else if (actionModal.value.action === 'escalate') {
    success = await store.escalateEvent(eventId, actionModal.value.resolveReason || 'p0', actionModal.value.note)
  }

  if (success) {
    actionModal.value.visible = false
  }
}
</script>

<template>
  <div class="workbench-view">
    <PatientContextHeader :patient="store.selectedPatient" />

    <div class="workbench-layout">
      <!-- Left Column: Patient List -->
      <section class="patient-sidebar card">
        <div class="card-header sidebar-header">
          <div class="search-box">
            <Search class="search-icon" />
            <input
              v-model="store.searchQuery"
              type="text"
              placeholder="搜索床号/姓名/ID..."
              class="search-input"
            >
          </div>
          <div class="filter-row">
            <select
              v-model="store.severityFilter"
              class="filter-select"
            >
              <option value="all">
                所有严重度
              </option>
              <option value="critical">
                极危重
              </option>
              <option value="high">
                高危
              </option>
              <option value="warning">
                中危
              </option>
              <option value="info">
                关注
              </option>
            </select>
            <button
              class="btn btn-secondary btn-icon-only"
              title="刷新"
              @click="store.fetchPatients"
            >
              <RefreshCw
                class="btn-icon"
                :class="{ spinning: store.loadingPatients }"
              />
            </button>
          </div>
        </div>

        <div class="patient-list">
          <LoadingState
            v-if="store.loadingPatients"
            text="正在加载患者..."
          />
          <EmptyState
            v-else-if="(store.filteredPatients || []).length === 0"
            title="无匹配患者"
          />
          <div
            v-for="p in store.filteredPatients"
            :key="p.patient_id"
            class="patient-card"
            :class="{ active: store.selectedPatientId === p.patient_id }"
            @click="store.selectPatient(p.patient_id)"
          >
            <div class="card-top">
              <span class="bed-tag">{{ p.bed }}</span>
              <span class="patient-name">{{ p.name }}</span>
              <RiskBadge :severity="p.highest_severity" />
            </div>
            <div class="card-bottom">
              <span class="events-count">活跃事件: {{ p.active_events_count }}</span>
              <span class="ward-text">{{ p.ward }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- Center Column: Event List & Details -->
      <section class="event-main">
        <div class="event-tabs card">
          <div class="card-header">
            <h3 class="panel-title">
              <Layers class="panel-icon" />
              当前活跃预警事件 ({{ (store.filteredEvents || []).length }})
            </h3>
            <div class="filter-group">
              <select
                v-model="store.statusFilter"
                class="filter-select"
              >
                <option value="all">
                  所有状态
                </option>
                <option value="open">
                  待签收
                </option>
                <option value="acknowledged">
                  已签收
                </option>
                <option value="assessing">
                  评估中
                </option>
                <option value="action_in_progress">
                  处置中
                </option>
                <option value="pending_review">
                  待复核
                </option>
                <option value="resolved">
                  已解除
                </option>
              </select>
            </div>
          </div>

          <div class="event-cards-container">
            <LoadingState
              v-if="store.loadingEvents"
              text="正在加载事件..."
            />
            <ErrorState
              v-else-if="store.errorMessage"
              :error="store.errorMessage"
              @retry="store.fetchEvents"
            />
            <EmptyState
              v-else-if="(store.filteredEvents || []).length === 0"
              title="当前无相关预警事件"
              description="该患者生命体征平稳，暂未触发危重症评分规则"
            />
            <div
              v-for="e in store.filteredEvents"
              :key="e.event_id"
              class="event-item card"
              :class="{ selected: store.selectedEvent?.event_id === e.event_id }"
              @click="store.selectEvent(e)"
            >
              <div class="event-header-row">
                <div class="event-title-group">
                  <RiskBadge
                    :severity="e.severity"
                    :pulse="true"
                  />
                  <RiskBadge :priority="e.priority" />
                  <h4 class="event-title">
                    {{ e.title }}
                  </h4>
                </div>
                <div class="event-status-group">
                  <RiskBadge :status="e.status" />
                  <span class="time-text">{{ new Date(e.created_at).toLocaleTimeString() }}</span>
                </div>
              </div>

              <p class="event-summary">
                {{ e.summary }}
              </p>

              <!-- Event Details Drawer if Selected -->
              <div
                v-if="store.selectedEvent?.event_id === e.event_id"
                class="event-details-panel"
              >
                <!-- Action Toolbar based on Status -->
                <div class="action-toolbar">
                  <span class="workflow-hint">临床处置流:</span>
                  <button
                    v-if="e.status === 'open'"
                    class="btn btn-primary btn-sm"
                    :disabled="store.actionLoading"
                    @click.stop="openActionModal('acknowledge')"
                  >
                    <CheckCircle2 class="btn-icon" /> 签收警报
                  </button>
                  <button
                    v-if="e.status === 'acknowledged'"
                    class="btn btn-primary btn-sm"
                    :disabled="store.actionLoading"
                    @click.stop="openActionModal('start_assessment')"
                  >
                    <Play class="btn-icon" /> 开始评估
                  </button>
                  <button
                    v-if="e.status === 'assessing' || e.status === 'action_in_progress'"
                    class="btn btn-primary btn-sm"
                    :disabled="store.actionLoading"
                    @click.stop="openActionModal('record_action')"
                  >
                    <FileCheck class="btn-icon" /> 记录干预
                  </button>
                  <button
                    v-if="e.status === 'action_in_progress'"
                    class="btn btn-secondary btn-sm"
                    :disabled="store.actionLoading"
                    @click.stop="openActionModal('schedule_review')"
                  >
                    <Clock class="btn-icon" /> 安排复核
                  </button>
                  <button
                    v-if="e.status !== 'resolved'"
                    class="btn btn-secondary btn-sm"
                    :disabled="store.actionLoading"
                    @click.stop="openActionModal('resolve')"
                  >
                    解除预警
                  </button>
                </div>

                <!-- Evidence Section -->
                <div class="evidence-box">
                  <h5 class="section-subtitle">
                    临床证据依据:
                  </h5>
                  <div
                    v-if="e.evidence.length === 0"
                    class="no-data"
                  >
                    无结构化证据项
                  </div>
                  <ul
                    v-else
                    class="evidence-list"
                  >
                    <li
                      v-for="ev in e.evidence"
                      :key="ev.evidence_id"
                      class="evidence-item"
                    >
                      <span class="evidence-dot">•</span>
                      <span class="evidence-desc">{{ ev.description }}</span>
                      <span class="evidence-time">({{ new Date(ev.observed_at).toLocaleTimeString() }})</span>
                    </li>
                  </ul>
                </div>

                <!-- Missing Data Warnings -->
                <div
                  v-if="e.missing_data && e.missing_data.length > 0"
                  class="missing-data-box"
                >
                  <h5 class="section-subtitle warning-text">
                    <AlertTriangle class="inline-icon" /> 缺失临床指标:
                  </h5>
                  <ul class="missing-list">
                    <li
                      v-for="(m, mIdx) in e.missing_data"
                      :key="mIdx"
                    >
                      {{ m.description }} ({{ m.impact }})
                    </li>
                  </ul>
                </div>

                <!-- Event History Timeline -->
                <div class="history-box">
                  <h5 class="section-subtitle">
                    <History class="inline-icon" /> 状态流转历史:
                  </h5>
                  <div
                    v-if="store.loadingHistory"
                    class="loading-mini"
                  >
                    加载流转历史...
                  </div>
                  <div
                    v-else
                    class="timeline-list"
                  >
                    <div
                      v-for="h in store.eventHistory"
                      :key="h.history_id"
                      class="timeline-node"
                    >
                      <div class="node-bullet" />
                      <div class="node-content">
                        <span class="node-action">{{ h.action }}</span>
                        <span class="node-actor">{{ h.actor_id }}</span>
                        <span class="node-time">{{ new Date(h.created_at).toLocaleTimeString() }}</span>
                        <p
                          v-if="h.notes"
                          class="node-notes"
                        >
                          {{ h.notes }}
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- Action Modal -->
    <div
      v-if="actionModal.visible"
      class="modal-overlay"
    >
      <div class="modal-card">
        <div class="modal-header">
          <h3>{{ actionModal.title }}</h3>
        </div>
        <div class="modal-body">
          <div
            v-if="actionModal.action === 'record_action'"
            class="form-group"
          >
            <label class="form-label">处置类型:</label>
            <select
              v-model="actionModal.actionType"
              class="form-select"
            >
              <option value="medication_adjustment">
                用药调整 / 输注加速
              </option>
              <option value="airway_intervention">
                气道管理 / 氧疗升级
              </option>
              <option value="fluid_resuscitation">
                液体复苏 / 血管活性药
              </option>
              <option value="diagnostic_order">
                紧急加急化验 / 影像检查
              </option>
              <option value="consultation_request">
                发起急会诊 / RRT 响应
              </option>
            </select>
            <label class="form-label mt-2">措施描述:</label>
            <textarea
              v-model="actionModal.actionDesc"
              placeholder="请输入临床处置明细..."
              class="form-input"
              rows="3"
            />
          </div>

          <div
            v-if="actionModal.action === 'schedule_review'"
            class="form-group"
          >
            <label class="form-label">复核时间 (分钟):</label>
            <select
              v-model="actionModal.reviewMinutes"
              class="form-select"
            >
              <option :value="15">
                15 分钟后
              </option>
              <option :value="30">
                30 分钟后
              </option>
              <option :value="60">
                1 小时后
              </option>
              <option :value="120">
                2 小时后
              </option>
            </select>
          </div>

          <div
            v-if="actionModal.action === 'resolve'"
            class="form-group"
          >
            <label class="form-label">解除原因:</label>
            <input
              v-model="actionModal.resolveReason"
              class="form-input"
              placeholder="输入解除原因..."
            >
          </div>

          <div class="form-group mt-2">
            <label class="form-label">处置批注 (可选):</label>
            <input
              v-model="actionModal.note"
              class="form-input"
              placeholder="输入操作备注..."
            >
          </div>
        </div>
        <div class="modal-footer">
          <button
            class="btn btn-secondary"
            @click="actionModal.visible = false"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            :disabled="store.actionLoading"
            @click="submitAction"
          >
            确认提交
          </button>
        </div>
      </div>
    </div>

    <!-- Conflict Dialog -->
    <ConflictDialog
      :visible="conflictDialogVisible"
      @resolve-conflict="() => { conflictDialogVisible = false; store.fetchEvents(); }"
      @cancel="conflictDialogVisible = false"
    />
  </div>
</template>

<style scoped>
.workbench-view {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.workbench-layout {
  display: grid;
  grid-template-columns: 320px 1fr;
  gap: 1.25rem;
  flex: 1;
  min-height: 0;
}

/* Patient Sidebar */
.patient-sidebar {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  height: calc(100vh - 170px);
}

.sidebar-header {
  flex-direction: column;
  align-items: stretch;
  gap: 0.75rem;
  padding: 0.875rem;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background-color: var(--bg-input);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  padding: 0.35rem 0.6rem;
}

.search-icon {
  width: 1rem;
  height: 1rem;
  color: var(--text-muted);
}

.search-input {
  border: none;
  background: none;
  outline: none;
  font-size: 0.8125rem;
  color: var(--text-primary);
  width: 100%;
}

.filter-row {
  display: flex;
  gap: 0.5rem;
}

.filter-select {
  flex: 1;
  padding: 0.35rem 0.5rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
  background-color: var(--bg-input);
  color: var(--text-primary);
  font-size: 0.75rem;
}

.btn-icon-only {
  padding: 0.35rem 0.5rem;
}

.btn-icon {
  width: 14px;
  height: 14px;
}

.patient-list {
  flex: 1;
  overflow-y: auto;
  padding: 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.patient-card {
  padding: 0.75rem;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background-color: var(--bg-card);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.patient-card:hover {
  border-color: var(--primary-400);
  background-color: var(--bg-subtle);
}

.patient-card.active {
  border-color: var(--primary-600);
  background-color: var(--primary-50);
}

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.35rem;
}

.bed-tag {
  font-weight: 700;
  font-family: var(--font-mono);
  font-size: 0.875rem;
  color: var(--primary-700);
}

.patient-name {
  font-weight: 600;
  font-size: 0.875rem;
  color: var(--text-primary);
}

.card-bottom {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: var(--text-muted);
}

/* Event Main Column */
.event-main {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 170px);
}

.event-tabs {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 1rem;
}

.panel-icon {
  width: 1.125rem;
  height: 1.125rem;
  color: var(--primary-600);
}

.event-cards-container {
  flex: 1;
  overflow-y: auto;
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.event-item {
  border: 1px solid var(--border-color);
  padding: 1.25rem;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.event-item:hover {
  border-color: var(--primary-400);
}

.event-item.selected {
  border-color: var(--primary-600);
  box-shadow: 0 0 0 1px var(--primary-600);
}

.event-header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.625rem;
}

.event-title-group {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}

.event-title {
  font-size: 1rem;
  font-weight: 600;
}

.event-status-group {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.time-text {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.event-summary {
  font-size: 0.875rem;
  color: var(--text-secondary);
  line-height: 1.6;
}

/* Details Panel */
.event-details-panel {
  margin-top: 1rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.action-toolbar {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  background-color: var(--bg-subtle);
  padding: 0.625rem 0.875rem;
  border-radius: var(--radius-sm);
}

.workflow-hint {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text-muted);
}

.btn-sm {
  padding: 0.35rem 0.75rem;
  font-size: 0.8125rem;
}

.section-subtitle {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 0.5rem;
  display: flex;
  align-items: center;
  gap: 0.35rem;
}

.warning-text {
  color: var(--color-high-text);
}

.inline-icon {
  width: 14px;
  height: 14px;
}

.evidence-list, .missing-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  font-size: 0.8125rem;
  color: var(--text-secondary);
}

.evidence-item {
  display: flex;
  align-items: baseline;
  gap: 0.5rem;
}

.evidence-dot {
  color: var(--primary-600);
}

.evidence-time {
  color: var(--text-muted);
  font-size: 0.75rem;
}

.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  padding-left: 0.5rem;
}

.timeline-node {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  position: relative;
}

.node-bullet {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: var(--primary-600);
  margin-top: 5px;
}

.node-content {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.8125rem;
}

.node-action {
  font-weight: 600;
  color: var(--text-primary);
}

.node-actor {
  background-color: var(--bg-subtle);
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 0.75rem;
}

.node-time {
  color: var(--text-muted);
  font-size: 0.75rem;
}

.node-notes {
  width: 100%;
  color: var(--text-muted);
  font-size: 0.75rem;
  margin-top: 0.2rem;
}

/* Modal styles */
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
  box-shadow: var(--shadow-xl);
  max-width: 32rem;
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

.form-group {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.form-label {
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--text-secondary);
}

.mt-2 {
  margin-top: 0.75rem;
}

.spinning {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
