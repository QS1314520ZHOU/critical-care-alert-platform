<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  FlaskConical,
  Plus,
  RefreshCw,
  Filter
} from 'lucide-vue-next'
import { apiClient } from '../api/client'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

interface GoldCase {
  case_id: string
  organization_id: string
  rule_id: string
  rule_version: number
  description: string
  source: string
  expected_score: number
  expected_severity: string
  expected_priority: string
  expected_event_generated: boolean
  last_verified_result: string
  created_by: string
  created_at: string
}

interface ScoringRule {
  rule_id: string
  rule_name: string
  version: number
  lifecycle_status: string
}

const cases = ref<GoldCase[]>([])
const rules = ref<ScoringRule[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const filterRuleId = ref('')
const showCreateModal = ref(false)

const createForm = ref({
  rule_id: '',
  rule_version: 0,
  description: '',
  source: '',
  expected_score: 0,
  expected_severity: 'warning',
  expected_priority: 'P2',
  expected_event_generated: true,
})

const resultColors: Record<string, string> = {
  pass: '#22c55e',
  fail: '#ef4444',
  skip: '#6b7280',
  '': '#d1d5db',
}

const resultLabels: Record<string, string> = {
  pass: '通过',
  fail: '失败',
  skip: '跳过',
  '': '未验证',
}

async function loadCases() {
  loading.value = true
  error.value = null
  try {
    const params = new URLSearchParams()
    if (filterRuleId.value) params.set('rule_id', filterRuleId.value)
    const res = await apiClient.get(`/scoring-rules/gold-standard/cases?${params.toString()}`)
    cases.value = res.data || []
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function loadRules() {
  try {
    const res = await apiClient.get('/scoring-rules')
    rules.value = res.data.rules || []
  } catch { /* ignore */ }
}

async function createCase() {
  if (!createForm.value.rule_id) return
  try {
    await apiClient.post('/scoring-rules/gold-standard/cases', createForm.value)
    showCreateModal.value = false
    createForm.value = {
      rule_id: '', rule_version: 0, description: '', source: '',
      expected_score: 0, expected_severity: 'warning', expected_priority: 'P2',
      expected_event_generated: true,
    }
    await loadCases()
  } catch (e: any) {
    alert(e?.response?.data?.detail || '创建失败')
  }
}

function formatTime(iso: string): string {
  if (!iso) return '--'
  return new Date(iso).toLocaleString('zh-CN')
}

onMounted(() => {
  loadCases()
  loadRules()
})
</script>

<template>
  <div class="gs-view">
    <header class="page-header">
      <div class="header-left">
        <FlaskConical class="header-icon" />
        <div>
          <h1 class="page-title">金标准病例管理</h1>
          <p class="page-subtitle">规则验证 · 回归测试 · 临床对照</p>
        </div>
      </div>
      <div class="header-actions">
        <button class="btn btn-outline" @click="loadCases">
          <RefreshCw class="btn-icon" /> 刷新
        </button>
        <button class="btn btn-primary" @click="showCreateModal = true">
          <Plus class="btn-icon" /> 新建病例
        </button>
      </div>
    </header>

    <!-- Filters -->
    <div class="filter-bar">
      <Filter class="filter-icon" />
      <select v-model="filterRuleId" class="filter-select" @change="loadCases">
        <option value="">全部规则</option>
        <option v-for="r in rules" :key="r.rule_id" :value="r.rule_id">
          {{ r.rule_name }} (v{{ r.version }})
        </option>
      </select>
      <span class="filter-count">共 {{ cases.length }} 个病例</span>
    </div>

    <LoadingState v-if="loading" text="加载金标准病例..." />
    <ErrorState v-else-if="error" :message="error" @retry="loadCases" />
    <EmptyState v-else-if="cases.length === 0" text="暂无金标准病例" />

    <template v-else>
      <!-- Stats -->
      <div class="stats-row">
        <div class="stat-card">
          <div class="stat-value">{{ cases.length }}</div>
          <div class="stat-label">总病例数</div>
        </div>
        <div class="stat-card">
          <div class="stat-value" style="color: #22c55e">{{ (cases || []).filter(c => c.last_verified_result === 'pass').length }}</div>
          <div class="stat-label">验证通过</div>
        </div>
        <div class="stat-card">
          <div class="stat-value" style="color: #ef4444">{{ (cases || []).filter(c => c.last_verified_result === 'fail').length }}</div>
          <div class="stat-label">验证失败</div>
        </div>
        <div class="stat-card">
          <div class="stat-value" style="color: #6b7280">{{ (cases || []).filter(c => !c.last_verified_result).length }}</div>
          <div class="stat-label">待验证</div>
        </div>
      </div>

      <!-- Cases Table -->
      <div class="cases-table">
        <div class="table-header">
          <span class="col-desc">描述</span>
          <span class="col-rule">关联规则</span>
          <span class="col-score">期望分数</span>
          <span class="col-severity">期望严重度</span>
          <span class="col-priority">期望优先级</span>
          <span class="col-result">验证结果</span>
          <span class="col-time">创建时间</span>
        </div>
        <div v-for="c in cases" :key="c.case_id" class="table-row">
          <span class="col-desc">{{ c.description || c.case_id.slice(0, 12) }}</span>
          <span class="col-rule mono">{{ c.rule_id.slice(0, 12) }}...</span>
          <span class="col-score">{{ c.expected_score }}</span>
          <span class="col-severity">{{ c.expected_severity || '--' }}</span>
          <span class="col-priority">{{ c.expected_priority || '--' }}</span>
          <span class="col-result">
            <span class="result-badge" :style="{ backgroundColor: resultColors[c.last_verified_result] || '#d1d5db' }">
              {{ resultLabels[c.last_verified_result] || '未验证' }}
            </span>
          </span>
          <span class="col-time">{{ formatTime(c.created_at) }}</span>
        </div>
      </div>
    </template>

    <!-- Create Modal -->
    <Teleport to="body">
      <div v-if="showCreateModal" class="modal-overlay" @click.self="showCreateModal = false">
        <div class="modal">
          <h3 class="modal-title">新建金标准病例</h3>
          <div class="modal-body">
            <div class="form-row">
              <label>关联规则 <span class="required">*</span></label>
              <select v-model="createForm.rule_id">
                <option value="">选择规则</option>
                <option v-for="r in rules" :key="r.rule_id" :value="r.rule_id">
                  {{ r.rule_name }} (v{{ r.version }})
                </option>
              </select>
            </div>
            <div class="form-row">
              <label>描述</label>
              <input v-model="createForm.description" placeholder="如：典型脓毒症患者" />
            </div>
            <div class="form-row">
              <label>来源</label>
              <input v-model="createForm.source" placeholder="如：ICU 病例回顾" />
            </div>
            <div class="form-row-group">
              <div class="form-row">
                <label>期望分数</label>
                <input v-model.number="createForm.expected_score" type="number" step="0.1" />
              </div>
              <div class="form-row">
                <label>期望严重度</label>
                <select v-model="createForm.expected_severity">
                  <option value="info">info</option>
                  <option value="warning">warning</option>
                  <option value="high">high</option>
                  <option value="critical">critical</option>
                </select>
              </div>
              <div class="form-row">
                <label>期望优先级</label>
                <select v-model="createForm.expected_priority">
                  <option value="P3">P3</option>
                  <option value="P2">P2</option>
                  <option value="P1">P1</option>
                  <option value="P0">P0</option>
                </select>
              </div>
            </div>
            <div class="form-row">
              <label class="checkbox-label">
                <input type="checkbox" v-model="createForm.expected_event_generated" />
                期望生成风险事件
              </label>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-outline" @click="showCreateModal = false">取消</button>
            <button class="btn btn-primary" @click="createCase">创建</button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.gs-view { padding: 1.5rem 2rem; max-width: 1200px; margin: 0 auto; }
.page-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.5rem; }
.header-left { display: flex; align-items: center; gap: 0.75rem; }
.header-icon { width: 2rem; height: 2rem; color: #8b5cf6; }
.page-title { font-size: 1.5rem; font-weight: 700; color: var(--text-primary); margin: 0; }
.page-subtitle { font-size: 0.875rem; color: var(--text-muted); margin: 0.25rem 0 0; }
.header-actions { display: flex; gap: 0.5rem; }

.btn { display: inline-flex; align-items: center; gap: 0.375rem; padding: 0.5rem 1rem; border-radius: var(--radius-sm); font-size: 0.875rem; font-weight: 500; cursor: pointer; border: 1px solid transparent; transition: all 0.15s; }
.btn-icon { width: 1rem; height: 1rem; }
.btn-primary { background: var(--primary-500); color: #fff; }
.btn-primary:hover { background: var(--primary-600); }
.btn-outline { background: transparent; color: var(--text-primary); border-color: var(--border-color); }
.btn-outline:hover { background: var(--bg-hover); }

.filter-bar { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 1.5rem; padding: 0.75rem 1rem; background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.filter-icon { width: 1rem; height: 1rem; color: var(--text-muted); }
.filter-select { padding: 0.375rem 0.75rem; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 0.875rem; }
.filter-count { margin-left: auto; font-size: 0.8125rem; color: var(--text-muted); }

.stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.5rem; }
.stat-card { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-md); padding: 1rem; text-align: center; }
.stat-value { font-size: 1.75rem; font-weight: 700; color: var(--text-primary); }
.stat-label { font-size: 0.8125rem; color: var(--text-muted); margin-top: 0.25rem; }

.cases-table { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: var(--radius-md); overflow: hidden; }
.table-header { display: grid; grid-template-columns: 2fr 1.5fr 1fr 1fr 1fr 1fr 1.5fr; gap: 0.5rem; padding: 0.75rem 1rem; background: var(--bg); border-bottom: 1px solid var(--border-color); font-size: 0.75rem; font-weight: 600; color: var(--text-muted); text-transform: uppercase; }
.table-row { display: grid; grid-template-columns: 2fr 1.5fr 1fr 1fr 1fr 1fr 1.5fr; gap: 0.5rem; padding: 0.625rem 1rem; border-bottom: 1px solid rgba(255,255,255,0.06); font-size: 0.8125rem; color: var(--text-primary); align-items: center; }
.table-row:hover { background: var(--bg-hover); }
.mono { font-family: monospace; font-size: 0.75rem; }
.result-badge { display: inline-block; padding: 0.125rem 0.5rem; border-radius: var(--radius-full); color: #fff; font-size: 0.6875rem; font-weight: 600; }

.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.5); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.modal { background: var(--bg-card); border-radius: var(--radius-lg); width: 90%; max-width: 520px; max-height: 85vh; overflow-y: auto; box-shadow: 0 20px 60px rgba(0,0,0,0.3); }
.modal-title { font-size: 1.125rem; font-weight: 700; padding: 1.25rem 1.5rem 0; margin: 0; color: var(--text-primary); }
.modal-body { padding: 1rem 1.5rem; }
.modal-footer { display: flex; justify-content: flex-end; gap: 0.5rem; padding: 0 1.5rem 1.25rem; }
.form-row { margin-bottom: 0.75rem; }
.form-row label { display: block; font-size: 0.8125rem; font-weight: 500; color: var(--text-secondary); margin-bottom: 0.25rem; }
.required { color: var(--color-danger); }
.form-row input, .form-row select { width: 100%; padding: 0.5rem 0.75rem; border: 1px solid var(--border-color); border-radius: var(--radius-sm); background: var(--bg-input); color: var(--text-primary); font-size: 0.875rem; box-sizing: border-box; }
.form-row-group { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem; }
.checkbox-label { display: flex !important; align-items: center; gap: 0.5rem; cursor: pointer; }
</style>
