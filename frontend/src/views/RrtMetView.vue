<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import {
  Phone,
  Clock,
  Users,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Filter
} from 'lucide-vue-next'
import { rrtApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'
// --- State ---
const calls = ref<any[]>([])
const stats = ref({ active_count: 0, avg_response_time_seconds: 0, success_rate: 0 })
const loading = ref(true)
const error = ref<string | null>(null)
const selectedCall = ref<any | null>(null)
const timeline = ref<any[]>([])
const showCreateModal = ref(false)
const showTransitionModal = ref(false)
const transitionTarget = ref('')
const transitionNote = ref('')
// Filters
const filterDept = ref('')
const filterSeverity = ref('')
// Create form
const createForm = ref({
  patient_id: '',
  encounter_id: '',
  patient_name: '',
  patient_age: 0,
  patient_gender: '',
  bed_code: '',
  dept_code: '',
  dept_name: '',
  trigger_type: 'manual_call',
  trigger_reason: '',
  severity: 'high',
  event_type: ''
})
// Status mapping
const statusColors: Record<string, string> = {
  pending: '#f59e0b',
  accepted: '#3b82f6',
  en_route: '#8b5cf6',
  on_scene: '#10b981',
  intervention: '#ef4444',
  completed: '#22c55e',
  cancelled: '#6b7280',
  timeout_escalted: '#ef4444'
}
const severityColors: Record<string, string> = {
  critical: '#ef4444',
  high: '#f97316',
  medium: '#f59e0b',
  low: '#22c55e'
}
// Computed
const filteredCalls = computed(() => {
  return (calls.value || []).filter(c => {
    if (filterDept.value && c.dept_code !== filterDept.value) return false
    if (filterSeverity.value && c.severity !== filterSeverity.value) return false
    return true
  })
})
const activeCalls = computed(() => (filteredCalls.value || []).filter(c => !['completed', 'cancelled'].includes(c.status)))
const completedCalls = computed(() => (filteredCalls.value || []).filter(c => ['completed', 'cancelled'].includes(c.status)))
// --- Data Loading ---
async function loadCalls() {
  loading.value = true
  error.value = null
  try {
    const data = await rrtApi.listCalls()
    calls.value = data.calls || []
    stats.value = await rrtApi.getStats()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}
async function selectCall(call: any) {
  selectedCall.value = call
  try {
    const data = await rrtApi.getTimeline(call.call_id)
    timeline.value = data.entries || []
  } catch {
    timeline.value = []
  }
}
async function loadStats() {
  try {
    stats.value = await rrtApi.getStats()
  } catch { /* ignore */ }
}
// --- Actions ---
async function createCall() {
  if (!createForm.value.patient_id || !createForm.value.encounter_id) return
  try {
    await rrtApi.createCall(createForm.value)
    showCreateModal.value = false
    createForm.value = {
      patient_id: '', encounter_id: '', patient_name: '', patient_age: 0,
      patient_gender: '', bed_code: '', dept_code: '', dept_name: '',
      trigger_type: 'manual_call', trigger_reason: '', severity: 'high', event_type: ''
    }
    await loadCalls()
  } catch (e: any) {
    alert(e?.response?.data?.detail || '创建失败')
  }
}
function openTransition(status: string) {
  transitionTarget.value = status
  transitionNote.value = ''
  showTransitionModal.value = true
}
async function executeTransition() {
  if (!selectedCall.value) return
  try {
    await rrtApi.transition(selectedCall.value.call_id, {
      target_status: transitionTarget.value,
      expected_version: selectedCall.value.version,
      note: transitionNote.value
    })
    showTransitionModal.value = false
    await selectCall(selectedCall.value)
    await loadCalls()
    await loadStats()
  } catch (e: any) {
    alert(e?.response?.data?.detail || '操作失败')
  }
}
function formatElapsed(seconds: number): string {
  if (!seconds) return '--'
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}分${s}秒`
}
function formatTime(iso: string): string {
  if (!iso) return '--'
  return new Date(iso).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}
function getTransitions(status: string): string[] {
  const map: Record<string, string[]> = {
    pending: ['accepted', 'cancelled'],
    accepted: ['en_route', 'cancelled'],
    en_route: ['on_scene', 'cancelled'],
    on_scene: ['intervention', 'cancelled'],
    intervention: ['completed', 'cancelled'],
    completed: [],
    cancelled: []
  }
  return map[status] || []
}
function transitionLabel(status: string): string {
  const labels: Record<string, string> = {
    accepted: '接受呼叫',
    en_route: '前往现场',
    on_scene: '到达现场',
    intervention: '开始处置',
    completed: '完成处置',
    cancelled: '取消呼叫'
  }
  return labels[status] || status
}
onMounted(loadCalls)
</script>
<template>
  <div class="rrt-view">
    <header class="page-header">
      <div class="header-left">
        <Phone class="header-icon" />
        <div>
          <h1 class="page-title">RRT/MET 快速反应团队</h1>
          <p class="page-subtitle">快速响应呼叫管理 · 状态追踪 · 时间轴</p>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-outline" @click="loadCalls">
          <RefreshCw class="btn-icon" /> 刷新
        </button>
        <button class="btn btn-primary" @click="showCreateModal = true">
          <Phone class="btn-icon" /> 发起呼叫
        </button>
      </div>
    </header>
    <!-- Stats -->
    <div class="stats-row">
      <div class="stat-card">
        <div class="stat-value">{{ stats.active_count }}</div>
        <div class="stat-label">活跃呼叫</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ formatElapsed(Math.round(stats.avg_response_time_seconds)) }}</div>
        <div class="stat-label">平均响应时间</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ stats.success_rate > 0 ? (stats.success_rate * 100).toFixed(0) + '%' : '--' }}</div>
        <div class="stat-label">处置完成率</div>
      </div>
    </div>
    <!-- Filters -->
    <div class="filter-bar">
      <Filter class="filter-icon" />
      <select v-model="filterDept" class="filter-select">
        <option value="">全部科室</option>
      </select>
      <select v-model="filterSeverity" class="filter-select">
        <option value="">全部严重度</option>
        <option value="critical">危急</option>
        <option value="high">高</option>
        <option value="medium">中</option>
        <option value="low">低</option>
      </select>
    </div>
    <!-- Content -->
    <LoadingState v-if="loading" text="加载 RRT 呼叫..." />
    <ErrorState v-else-if="error" :message="error" @retry="loadCalls" />
    <EmptyState v-else-if="activeCalls.length === 0 && completedCalls.length === 0" text="暂无 RRT 呼叫记录" />
    <template v-else>
      <!-- Active Calls -->
      <section v-if="activeCalls.length > 0" class="section">
        <h2 class="section-title">
          <AlertTriangle class="section-icon" style="color: var(--color-warning);" />
          活跃呼叫 ({{ activeCalls.length }})
        </h2>
        <div class="call-grid">
          <div
            v-for="call in activeCalls"
            :key="call.call_id"
            class="call-card"
            :class="{ selected: selectedCall?.call_id === call.call_id }"
            @click="selectCall(call)"
          >
            <div class="call-header">
              <span class="call-status" :style="{ backgroundColor: statusColors[call.status] || '#6b7280' }">
                {{ call.status_label }}
              </span>
              <span class="call-severity" :style="{ color: severityColors[call.severity] || '#6b7280' }">
                {{ call.severity }}
              </span>
            </div>
            <div class="call-patient">
              <strong>{{ call.patient_name || call.patient_id }}</strong>
              <span class="call-bed">{{ call.bed_code }} · {{ call.dept_name }}</span>
            </div>
            <div class="call-meta">
              <span><Clock class="meta-icon" /> {{ formatElapsed(call.elapsed_seconds) }}</span>
              <span><Users class="meta-icon" /> {{ call.team_members?.length || 0 }} 人</span>
            </div>
            <div class="call-trigger">{{ call.trigger_reason || call.trigger_type }}</div>
            <div class="call-transitions">
              <button
                v-for="t in getTransitions(call.status)"
                :key="t"
                class="btn btn-sm"
                :class="t === 'cancelled' ? 'btn-danger' : 'btn-primary'"
                @click.stop="transitionTarget = t; openTransition(t)"
              >
                {{ transitionLabel(t) }}
              </button>
            </div>
          </div>
        </div>
      </section>
      <!-- Completed Calls -->
      <section v-if="completedCalls.length > 0" class="section">
        <h2 class="section-title">
          <CheckCircle2 class="section-icon" style="color: var(--color-success);" />
          已完成 ({{ completedCalls.length }})
        </h2>
        <div class="call-grid">
          <div
            v-for="call in completedCalls"
            :key="call.call_id"
            class="call-card completed"
            :class="{ selected: selectedCall?.call_id === call.call_id }"
            @click="selectCall(call)"
          >
            <div class="call-header">
              <span class="call-status" :style="{ backgroundColor: statusColors[call.status] || '#6b7280' }">
                {{ call.status_label }}
              </span>
            </div>
            <div class="call-patient">
              <strong>{{ call.patient_name || call.patient_id }}</strong>
              <span class="call-bed">{{ call.bed_code }} · {{ call.dept_name }}</span>
            </div>
          </div>
        </div>
      </section>
      <!-- Timeline Panel -->
      <section v-if="selectedCall" class="timeline-panel">
        <h3 class="timeline-title">
          <Clock class="section-icon" /> {{ selectedCall.patient_name }} — 时间轴
        </h3>
        <div class="timeline-list">
          <div v-for="entry in timeline" :key="entry.entry_id" class="timeline-entry">
            <div class="timeline-dot" :style="{ backgroundColor: statusColors[entry.status] || '#6b7280' }" />
            <div class="timeline-content">
              <div class="timeline-time">{{ formatTime(entry.timestamp) }}</div>
              <div class="timeline-status">{{ entry.status }}</div>
              <div v-if="entry.note" class="timeline-note">{{ entry.note }}</div>
              <div class="timeline-actor">{{ entry.actor_name || entry.actor_id }}</div>
            </div>
          </div>
          <div v-if="timeline.length === 0" class="timeline-empty">暂无时间轴记录</div>
        </div>
      </section>
    </template>
    <!-- Create Modal -->
    <Teleport to="body">
      <div v-if="showCreateModal" class="modal-overlay" @click.self="showCreateModal = false">
        <div class="modal">
          <h3 class="modal-title">发起 RRT/MET 呼叫</h3>
          <div class="modal-body">
            <div class="form-row">
              <label>患者 ID <span class="required">*</span></label>
              <input v-model="createForm.patient_id" placeholder="患者唯一标识" />
            </div>
            <div class="form-row">
              <label>就诊 ID <span class="required">*</span></label>
              <input v-model="createForm.encounter_id" placeholder="就诊唯一标识" />
            </div>
            <div class="form-row">
              <label>患者姓名</label>
              <input v-model="createForm.patient_name" />
            </div>
            <div class="form-row-group">
              <div class="form-row">
                <label>年龄</label>
                <input v-model.number="createForm.patient_age" type="number" />
              </div>
              <div class="form-row">
                <label>性别</label>
                <select v-model="createForm.patient_gender">
                  <option value="">未选择</option>
                  <option value="male">男</option>
                  <option value="female">女</option>
                </select>
              </div>
            </div>
            <div class="form-row-group">
              <div class="form-row">
                <label>床号</label>
                <input v-model="createForm.bed_code" />
              </div>
              <div class="form-row">
                <label>科室代码</label>
                <input v-model="createForm.dept_code" />
              </div>
              <div class="form-row">
                <label>科室名称</label>
                <input v-model="createForm.dept_name" />
              </div>
            </div>
            <div class="form-row-group">
              <div class="form-row">
                <label>触发方式</label>
                <select v-model="createForm.trigger_type">
                  <option value="manual_call">人工呼叫</option>
                  <option value="auto_trigger">自动触发</option>
                  <option value="nurse_call">护士呼叫</option>
                  <option value="physician_call">医师呼叫</option>
                </select>
              </div>
              <div class="form-row">
                <label>严重程度</label>
                <select v-model="createForm.severity">
                  <option value="critical">危急</option>
                  <option value="high">高</option>
                  <option value="medium">中</option>
                  <option value="low">低</option>
                </select>
              </div>
            </div>
            <div class="form-row">
              <label>触发原因</label>
              <textarea v-model="createForm.trigger_reason" rows="2" placeholder="描述触发原因..." />
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-outline" @click="showCreateModal = false">取消</button>
            <button class="btn btn-primary" @click="createCall">发起呼叫</button>
          </div>
        </div>
      </div>
    </Teleport>
    <!-- Transition Modal -->
    <Teleport to="body">
      <div v-if="showTransitionModal" class="modal-overlay" @click.self="showTransitionModal = false">
        <div class="modal modal-sm">
          <h3 class="modal-title">{{ transitionLabel(transitionTarget) }}</h3>
          <div class="modal-body">
            <div class="form-row">
              <label>备注</label>
              <textarea v-model="transitionNote" rows="3" placeholder="操作备注..." />
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-outline" @click="showTransitionModal = false">取消</button>
            <button class="btn btn-primary" @click="executeTransition">确认</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>
<style scoped>
.rrt-view {
  padding: 1.5rem 2rem;
  max-width: 1400px;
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
  color: var(--color-danger);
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
.header-actions {
  display: flex;
  gap: 0.5rem;
}
/* Buttons */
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
.btn-icon {
  width: 1rem;
  height: 1rem;
}
.btn-primary {
  background: var(--primary-500);
  color: #fff;
  border-color: var(--primary-600);
}
.btn-primary:hover {
  background: var(--primary-600);
}
.btn-outline {
  background: transparent;
  color: var(--text-primary);
  border-color: var(--border-color);
}
.btn-outline:hover {
  background: var(--bg-hover);
}
.btn-danger {
  background: var(--color-danger);
  color: #fff;
}
.btn-danger:hover {
  background: #dc2626;
}
.btn-sm {
  padding: 0.25rem 0.625rem;
  font-size: 0.75rem;
}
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
  text-align: center;
}
.stat-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: var(--text-primary);
}
.stat-label {
  font-size: 0.8125rem;
  color: var(--text-muted);
  margin-top: 0.25rem;
}
/* Filter */
.filter-bar {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 1.5rem;
  padding: 0.75rem 1rem;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
}
.filter-icon {
  width: 1rem;
  height: 1rem;
  color: var(--text-muted);
}
.filter-select {
  padding: 0.375rem 0.75rem;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 0.875rem;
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
.section-icon {
  width: 1.25rem;
  height: 1.25rem;
}
/* Call Cards */
.call-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 1rem;
}
.call-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1rem;
  cursor: pointer;
  transition: all 0.15s;
}
.call-card:hover {
  border-color: var(--primary-400);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
.call-card.selected {
  border-color: var(--primary-500);
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2);
}
.call-card.completed {
  opacity: 0.7;
}
.call-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.75rem;
}
.call-status {
  display: inline-block;
  padding: 0.125rem 0.625rem;
  border-radius: var(--radius-full);
  color: #fff;
  font-size: 0.75rem;
  font-weight: 600;
}
.call-severity {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
}
.call-patient {
  margin-bottom: 0.5rem;
}
.call-patient strong {
  font-size: 1rem;
  color: var(--text-primary);
}
.call-bed {
  display: block;
  font-size: 0.8125rem;
  color: var(--text-muted);
  margin-top: 0.125rem;
}
.call-meta {
  display: flex;
  gap: 1rem;
  font-size: 0.8125rem;
  color: var(--text-secondary);
  margin-bottom: 0.5rem;
}
.meta-icon {
  width: 0.875rem;
  height: 0.875rem;
  vertical-align: -0.125rem;
}
.call-trigger {
  font-size: 0.8125rem;
  color: var(--text-muted);
  margin-bottom: 0.75rem;
  line-height: 1.4;
}
.call-transitions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}
/* Timeline */
.timeline-panel {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1.25rem;
  margin-top: 1.5rem;
}
.timeline-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 1rem;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0 0 1rem;
}
.timeline-list {
  position: relative;
  padding-left: 1.5rem;
}
.timeline-list::before {
  content: '';
  position: absolute;
  left: 0.375rem;
  top: 0;
  bottom: 0;
  width: 2px;
  background: var(--border-color);
}
.timeline-entry {
  position: relative;
  padding-bottom: 1.25rem;
}
.timeline-entry:last-child {
  padding-bottom: 0;
}
.timeline-dot {
  position: absolute;
  left: -1.5rem;
  top: 0.25rem;
  width: 0.75rem;
  height: 0.75rem;
  border-radius: 50%;
  border: 2px solid var(--bg-card);
}
.timeline-content {
  padding-left: 0.5rem;
}
.timeline-time {
  font-size: 0.75rem;
  color: var(--text-muted);
}
.timeline-status {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0.125rem 0;
}
.timeline-note {
  font-size: 0.8125rem;
  color: var(--text-secondary);
  margin: 0.25rem 0;
}
.timeline-actor {
  font-size: 0.75rem;
  color: var(--text-muted);
}
.timeline-empty {
  font-size: 0.875rem;
  color: var(--text-muted);
  padding: 1rem 0;
}
/* Modal */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}
.modal {
  background: var(--bg-card);
  border-radius: var(--radius-lg);
  width: 90%;
  max-width: 560px;
  max-height: 85vh;
  overflow-y: auto;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}
.modal-sm {
  max-width: 400px;
}
.modal-title {
  font-size: 1.125rem;
  font-weight: 700;
  padding: 1.25rem 1.5rem 0;
  margin: 0;
  color: var(--text-primary);
}
.modal-body {
  padding: 1rem 1.5rem;
}
.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  padding: 0 1.5rem 1.25rem;
}
/* Form */
.form-row {
  margin-bottom: 0.75rem;
}
.form-row label {
  display: block;
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 0.25rem;
}
.required {
  color: var(--color-danger);
}
.form-row input,
.form-row select,
.form-row textarea {
  width: 100%;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 0.875rem;
  box-sizing: border-box;
}
.form-row-group {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 0.75rem;
}
</style>