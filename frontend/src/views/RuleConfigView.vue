<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  Sliders,
  Plus,
  RefreshCw,
  FileText,
  Tag,
  History
} from 'lucide-vue-next'
import { apiClient } from '../api/client'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

interface ScoringRule {
  rule_id: string
  version: number
  rule_name: string
  rule_type: string
  score_system: string
  config_json: Record<string, unknown>
  content_hash: string
  description: string
  authority: string
  lifecycle_status: string
  is_active: boolean
  created_by: string
  created_at: string
  submitted_at: string | null
  approved_at: string | null
  review_comment: string
  rejection_reason: string
}

interface ApprovalRecord {
  record_id: string
  rule_id: string
  version: number
  action: string
  actor_id: string
  comment: string
  timestamp: string
}

const rules = ref<ScoringRule[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const totalCount = ref(0)
const filterStatus = ref('')
const filterType = ref('')
const selectedRule = ref<ScoringRule | null>(null)
const versions = ref<ScoringRule[]>([])
const approvals = ref<ApprovalRecord[]>([])
const showCreateModal = ref(false)
const showTransitionModal = ref(false)
const transitionTarget = ref('')
const transitionComment = ref('')

const createForm = ref({
  rule_name: '',
  rule_type: 'sofa',
  score_system: '',
  description: '',
  authority: '',
})

const statusColors: Record<string, string> = {
  draft: '#6b7280',
  validating: '#3b82f6',
  validated: '#8b5cf6',
  pending_review: '#f59e0b',
  approved: '#10b981',
  active: '#22c55e',
  retired: '#6b7280',
  rejected: '#ef4444',
}

const statusLabels: Record<string, string> = {
  draft: '草稿',
  validating: '验证中',
  validated: '已验证',
  pending_review: '待审批',
  approved: '已批准',
  active: '激活',
  retired: '已退役',
  rejected: '已拒绝',
}

const allowedTransitions: Record<string, string[]> = {
  draft: ['validating', 'rejected'],
  validating: ['validated', 'rejected'],
  validated: ['pending_review', 'rejected'],
  pending_review: ['approved', 'rejected'],
  approved: ['active', 'rejected'],
  active: ['retired'],
  retired: [],
  rejected: [],
}

async function loadRules() {
  loading.value = true
  error.value = null
  try {
    const params = new URLSearchParams()
    if (filterStatus.value) params.set('status', filterStatus.value)
    if (filterType.value) params.set('rule_type', filterType.value)
    const res = await apiClient.get(`/scoring-rules?${params.toString()}`)
    rules.value = res.data.rules || []
    totalCount.value = res.data.total_count || 0
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function selectRule(rule: ScoringRule) {
  selectedRule.value = rule
  try {
    const [versionsRes, approvalsRes] = await Promise.all([
      apiClient.get(`/scoring-rules/${rule.rule_id}/versions`),
      apiClient.get(`/scoring-rules/${rule.rule_id}/approvals`),
    ])
    versions.value = versionsRes.data || []
    approvals.value = approvalsRes.data || []
  } catch {
    versions.value = []
    approvals.value = []
  }
}

async function createRule() {
  if (!createForm.value.rule_name || !createForm.value.rule_type) return
  try {
    await apiClient.post('/scoring-rules', createForm.value)
    showCreateModal.value = false
    createForm.value = { rule_name: '', rule_type: 'sofa', score_system: '', description: '', authority: '' }
    await loadRules()
  } catch (e: any) {
    alert(e?.response?.data?.detail || '创建失败')
  }
}

function openTransition(status: string) {
  transitionTarget.value = status
  transitionComment.value = ''
  showTransitionModal.value = true
}

async function executeTransition() {
  if (!selectedRule.value) return
  try {
    await apiClient.post(
      `/scoring-rules/${selectedRule.value.rule_id}/versions/${selectedRule.value.version}/transition`,
      { target_status: transitionTarget.value, comment: transitionComment.value }
    )
    showTransitionModal.value = false
    await selectRule(selectedRule.value)
    await loadRules()
  } catch (e: any) {
    alert(e?.response?.data?.detail || '操作失败')
  }
}

function formatTime(iso: string): string {
  if (!iso) return '--'
  return new Date(iso).toLocaleString('zh-CN')
}

onMounted(loadRules)
</script>

<template>
  <div class="rule-config-view">
    <header class="page-header">
      <div class="header-left">
        <Sliders class="header-icon" />
        <div>
          <h1 class="page-title">评分规则配置</h1>
          <p class="page-subtitle">版本化管理 · 审批流程 · 金标准验证</p>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-outline" @click="loadRules">
          <RefreshCw class="btn-icon" /> 刷新
        </button>
        <button class="btn btn-primary" @click="showCreateModal = true">
          <Plus class="btn-icon" /> 新建规则
        </button>
      </div>
    </header>

    <!-- Filters -->
    <div class="filter-bar">
      <select v-model="filterStatus" class="filter-select" @change="loadRules">
        <option value="">全部状态</option>
        <option v-for="(label, key) in statusLabels" :key="key" :value="key">{{ label }}</option>
      </select>
      <select v-model="filterType" class="filter-select" @change="loadRules">
        <option value="">全部类型</option>
        <option value="sofa">SOFA</option>
        <option value="news2">NEWS2</option>
        <option value="qsofa">qSOFA</option>
        <option value="custom">自定义</option>
      </select>
      <span class="filter-count">共 {{ totalCount }} 条规则</span>
    </div>

    <LoadingState v-if="loading" text="加载规则列表..." />
    <ErrorState v-else-if="error" :message="error" @retry="loadRules" />
    <EmptyState v-else-if="rules.length === 0" text="暂无评分规则" />

    <template v-else>
      <div class="rule-layout">
        <!-- Rule List -->
        <div class="rule-list">
          <div
            v-for="rule in rules"
            :key="rule.rule_id"
            class="rule-card"
            :class="{ selected: selectedRule?.rule_id === rule.rule_id }"
            @click="selectRule(rule)"
          >
            <div class="rule-header">
              <span class="rule-status" :style="{ backgroundColor: statusColors[rule.lifecycle_status] || '#6b7280' }">
                {{ statusLabels[rule.lifecycle_status] || rule.lifecycle_status }}
              </span>
              <span v-if="rule.is_active" class="active-badge">激活</span>
            </div>
            <div class="rule-name">{{ rule.rule_name }}</div>
            <div class="rule-meta">
              <span><Tag class="meta-icon" /> {{ rule.rule_type }}</span>
              <span>v{{ rule.version }}</span>
              <span>{{ rule.score_system }}</span>
            </div>
            <div v-if="rule.description" class="rule-desc">{{ rule.description }}</div>
            <div class="rule-footer">
              <span class="rule-hash">{{ rule.content_hash.slice(0, 8) }}</span>
              <span>{{ formatTime(rule.created_at) }}</span>
            </div>
          </div>
        </div>

        <!-- Detail Panel -->
        <div v-if="selectedRule" class="detail-panel">
          <h3 class="detail-title">{{ selectedRule.rule_name }}</h3>

          <div class="detail-section">
            <div class="detail-row">
              <span class="detail-label">规则 ID</span>
              <span class="detail-value mono">{{ selectedRule.rule_id }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">当前版本</span>
              <span class="detail-value">v{{ selectedRule.version }}</span>
            </div>
            <div class="detail-row">
              <span class="detail-label">状态</span>
              <span class="rule-status" :style="{ backgroundColor: statusColors[selectedRule.lifecycle_status] }">
                {{ statusLabels[selectedRule.lifecycle_status] }}
              </span>
            </div>
            <div class="detail-row">
              <span class="detail-label">内容哈希</span>
              <span class="detail-value mono">{{ selectedRule.content_hash }}</span>
            </div>
            <div v-if="selectedRule.authority" class="detail-row">
              <span class="detail-label">权威来源</span>
              <span class="detail-value">{{ selectedRule.authority }}</span>
            </div>
          </div>

          <!-- Transitions -->
          <div v-if="allowedTransitions[selectedRule.lifecycle_status]?.length" class="detail-section">
            <h4 class="section-subtitle">可用操作</h4>
            <div class="transition-buttons">
              <button
                v-for="t in allowedTransitions[selectedRule.lifecycle_status]"
                :key="t"
                class="btn btn-sm"
                :class="t === 'rejected' ? 'btn-danger' : 'btn-primary'"
                @click="openTransition(t)"
              >
                {{ statusLabels[t] || t }}
              </button>
            </div>
          </div>

          <!-- Versions -->
          <div v-if="versions.length > 0" class="detail-section">
            <h4 class="section-subtitle">
              <History class="section-icon" /> 版本历史 ({{ versions.length }})
            </h4>
            <div class="version-list">
              <div v-for="v in versions" :key="v.version" class="version-item" :class="{ active: v.is_active }">
                <span class="version-num">v{{ v.version }}</span>
                <span class="rule-status sm" :style="{ backgroundColor: statusColors[v.lifecycle_status] }">
                  {{ statusLabels[v.lifecycle_status] }}
                </span>
                <span v-if="v.is_active" class="active-badge sm">激活</span>
                <span class="version-time">{{ formatTime(v.created_at) }}</span>
              </div>
            </div>
          </div>

          <!-- Approvals -->
          <div v-if="approvals.length > 0" class="detail-section">
            <h4 class="section-subtitle">
              <FileText class="section-icon" /> 审批记录 ({{ approvals.length }})
            </h4>
            <div class="approval-list">
              <div v-for="a in approvals" :key="a.record_id" class="approval-item">
                <span class="approval-action">{{ a.action }}</span>
                <span class="approval-actor">{{ a.actor_id }}</span>
                <span v-if="a.comment" class="approval-comment">{{ a.comment }}</span>
                <span class="approval-time">{{ formatTime(a.timestamp) }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- Create Modal -->
    <Teleport to="body">
      <div v-if="showCreateModal" class="modal-overlay" @click.self="showCreateModal = false">
        <div class="modal">
          <h3 class="modal-title">新建评分规则</h3>
          <div class="modal-body">
            <div class="form-row">
              <label>规则名称 <span class="required">*</span></label>
              <input v-model="createForm.rule_name" placeholder="如：经典 SOFA 1996" />
            </div>
            <div class="form-row-group">
              <div class="form-row">
                <label>规则类型 <span class="required">*</span></label>
                <select v-model="createForm.rule_type">
                  <option value="sofa">SOFA</option>
                  <option value="news2">NEWS2</option>
                  <option value="qsofa">qSOFA</option>
                  <option value="custom">自定义</option>
                </select>
              </div>
              <div class="form-row">
                <label>评分体系</label>
                <input v-model="createForm.score_system" placeholder="如：sofa_classic_1996" />
              </div>
            </div>
            <div class="form-row">
              <label>描述</label>
              <textarea v-model="createForm.description" rows="2" />
            </div>
            <div class="form-row">
              <label>权威来源</label>
              <input v-model="createForm.authority" placeholder="如：Crit Care Med 1996" />
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-outline" @click="showCreateModal = false">取消</button>
            <button class="btn btn-primary" @click="createRule">创建</button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Transition Modal -->
    <Teleport to="body">
      <div v-if="showTransitionModal" class="modal-overlay" @click.self="showTransitionModal = false">
        <div class="modal modal-sm">
          <h3 class="modal-title">{{ statusLabels[transitionTarget] }}</h3>
          <div class="modal-body">
            <div class="form-row">
              <label>审批意见</label>
              <textarea v-model="transitionComment" rows="3" placeholder="备注..." />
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
.rule-config-view { padding: 1.5rem 2rem; max-width: 1400px; margin: 0 auto; }
.page-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.5rem; }
.header-left { display: flex; align-items: center; gap: 0.75rem; }
.header-icon { width: 2rem; height: 2rem; color: var(--primary-500); }
.page-title { font-size: 1.5rem; font-weight: 700; color: var(--text-primary); margin: 0; }
.page-subtitle { font-size: 0.875rem; color: var(--text-muted); margin: 0.25rem 0 0; }
.header-actions { display: flex; gap: 0.5rem; }

.btn { display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.5rem 1rem; border-radius: var(--radius-sm); font-size: 0.875rem; font-weight: 500; cursor: pointer; border: 1px solid transparent; transition: all 0.15s; }
.btn-icon { width: 1rem; height: 1rem; }
.btn-primary { background: var(--primary-500); color: #fff; }
.btn-primary:hover { background: var(--primary-600); }
.btn-outline { background: transparent; color: var(--text-primary); border-color: var(--border-color); }
.btn-outline:hover { background: var(--bg-hover); }
.btn-danger { background: var(--color-danger); color: #fff; }
.btn-sm { padding: 0.25rem 0.625rem; font-size: 0.75rem; }

.filter-bar { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 1.5rem; padding: 0.75rem 1rem; background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.filter-select { padding: 0.375rem 0.75rem; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 0.875rem; }
.filter-count { margin-left: auto; font-size: 0.8125rem; color: var(--text-muted); }

.rule-layout { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
@media (max-width: 1024px) { .rule-layout { grid-template-columns: 1fr; } }

.rule-list { display: flex; flex-direction: column; gap: 0.75rem; }
.rule-card { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-md); padding: 1rem; cursor: pointer; transition: all 0.15s; }
.rule-card:hover { border-color: var(--primary-400); }
.rule-card.selected { border-color: var(--primary-500); box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2); }

.rule-header { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem; }
.rule-status { display: inline-block; padding: 0.125rem 0.5rem; border-radius: var(--radius-full); color: #fff; font-size: 0.6875rem; font-weight: 600; }
.rule-status.sm { font-size: 0.625rem; padding: 0.0625rem 0.375rem; }
.active-badge { display: inline-block; padding: 0.125rem 0.5rem; border-radius: var(--radius-full); background: #dcfce7; color: #16a34a; font-size: 0.6875rem; font-weight: 600; }
.active-badge.sm { font-size: 0.625rem; }

.rule-name { font-size: 1rem; font-weight: 600; color: var(--text-primary); margin-bottom: 0.375rem; }
.rule-meta { display: flex; gap: 0.75rem; font-size: 0.75rem; color: var(--text-secondary); }
.meta-icon { width: 0.875rem; height: 0.875rem; vertical-align: -0.125rem; }
.rule-desc { font-size: 0.8125rem; color: var(--text-muted); margin-top: 0.375rem; }
.rule-footer { display: flex; justify-content: space-between; font-size: 0.6875rem; color: var(--text-muted); margin-top: 0.5rem; }
.rule-hash { font-family: monospace; }

.detail-panel { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-md); padding: 1.25rem; }
.detail-title { font-size: 1.125rem; font-weight: 700; color: var(--text-primary); margin: 0 0 1rem; }
.detail-section { margin-bottom: 1.25rem; padding-bottom: 1.25rem; border-bottom: 1px solid var(--border-color); }
.detail-section:last-child { border-bottom: none; margin-bottom: 0; padding-bottom: 0; }
.detail-row { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.375rem; font-size: 0.875rem; }
.detail-label { color: var(--text-muted); min-width: 80px; }
.detail-value { color: var(--text-primary); }
.detail-value.mono { font-family: monospace; font-size: 0.8125rem; }
.section-subtitle { display: flex; align-items: center; gap: 0.375rem; font-size: 0.875rem; font-weight: 600; color: var(--text-primary); margin: 0 0 0.75rem; }
.section-icon { width: 1rem; height: 1rem; }
.transition-buttons { display: flex; gap: 0.5rem; flex-wrap: wrap; }

.version-list { display: flex; flex-direction: column; gap: 0.375rem; }
.version-item { display: flex; align-items: center; gap: 0.5rem; font-size: 0.8125rem; padding: 0.375rem 0.5rem; border-radius: var(--radius-sm); }
.version-item.active { background: rgba(34, 197, 94, 0.1); }
.version-num { font-family: monospace; font-weight: 600; min-width: 2.5rem; }
.version-time { margin-left: auto; color: var(--text-muted); font-size: 0.75rem; }

.approval-list { display: flex; flex-direction: column; gap: 0.375rem; }
.approval-item { display: flex; align-items: center; gap: 0.5rem; font-size: 0.8125rem; padding: 0.375rem 0; border-bottom: 1px solid rgba(255,255,255,0.06); }
.approval-action { font-weight: 600; min-width: 100px; }
.approval-actor { color: var(--text-secondary); }
.approval-comment { color: var(--text-muted); flex: 1; }
.approval-time { color: var(--text-muted); font-size: 0.75rem; }

.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.5); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.modal { background: var(--bg-card); border-radius: var(--radius-lg); width: 90%; max-width: 520px; max-height: 85vh; overflow-y: auto; box-shadow: 0 20px 60px rgba(0,0,0,0.3); }
.modal-sm { max-width: 400px; }
.modal-title { font-size: 1.125rem; font-weight: 700; padding: 1.25rem 1.5rem 0; margin: 0; color: var(--text-primary); }
.modal-body { padding: 1rem 1.5rem; }
.modal-footer { display: flex; justify-content: flex-end; gap: 0.5rem; padding: 0 1.5rem 1.25rem; }
.form-row { margin-bottom: 0.75rem; }
.form-row label { display: block; font-size: 0.8125rem; font-weight: 500; color: var(--text-secondary); margin-bottom: 0.25rem; }
.required { color: var(--color-danger); }
.form-row input, .form-row select, .form-row textarea { width: 100%; padding: 0.5rem 0.75rem; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 0.875rem; box-sizing: border-box; }
.form-row-group { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
</style>
