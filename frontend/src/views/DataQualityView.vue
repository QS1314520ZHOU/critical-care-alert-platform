<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ShieldAlert, RefreshCw, Plus, CheckCircle2 } from 'lucide-vue-next'
import { dataQualityApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const issues = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterSeverity = ref('')

const createForm = ref({
  issue_type: '',
  source: '',
  patient_id: '',
  description: '',
  severity: 'medium',
  affected_fields: ''
})

const severityColors: Record<string, string> = {
  critical: '#ef4444',
  high: '#f97316',
  medium: '#f59e0b',
  low: '#3b82f6',
  info: '#6b7280'
}

const statusColors: Record<string, string> = {
  open: '#ef4444',
  investigating: '#f59e0b',
  resolved: '#22c55e',
  dismissed: '#6b7280'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterSeverity.value) params.severity = filterSeverity.value
    const data = await dataQualityApi.list(params)
    issues.value = data.issues || []
    stats.value = await dataQualityApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await dataQualityApi.get(id) } catch { selected.value = null }
}

async function resolveIssue(id: string) {
  try {
    await dataQualityApi.resolve(id, { resolution: '已修复', notes: '' })
    await viewDetail(id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

async function createIssue() {
  try {
    await dataQualityApi.create(createForm.value)
    showCreateModal.value = false
    createForm.value = { issue_type: '', source: '', patient_id: '', description: '', severity: 'medium', affected_fields: '' }
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><ShieldAlert class="w-6 h-6" /> 数据质量监控</h1>
      <div class="flex gap-2">
        <select v-model="filterSeverity" class="input-field text-sm" @change="loadData">
          <option value="">全部严重度</option>
          <option value="critical">危急</option>
          <option value="high">高</option>
          <option value="medium">中</option>
          <option value="low">低</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />上报问题</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">问题总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">待处理</div><div class="stat-value text-red-600">{{ stats.open_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">调查中</div><div class="stat-value text-amber-600">{{ stats.investigating_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已解决</div><div class="stat-value text-green-600">{{ stats.resolved_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="issues.length === 0" title="暂无数据质量问题" description="当前没有数据质量事件" />

    <div v-else class="space-y-3">
      <div v-for="i in issues" :key="i.issue_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(i.issue_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold text-sm">{{ i.issue_type }}</div>
            <div class="text-xs text-gray-500 mt-1">来源: {{ i.source }} · {{ i.description }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: severityColors[i.severity] }">{{ i.severity }}</span>
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[i.status] }">{{ i.status_label || i.status }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">质量问题详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">类型:</span> {{ selected.issue_type }}</div>
          <div><span class="text-gray-500">来源:</span> {{ selected.source }}</div>
          <div><span class="text-gray-500">严重度:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: severityColors[selected.severity] }">{{ selected.severity }}</span></div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status }}</span></div>
          <div class="col-span-2"><span class="text-gray-500">描述:</span> {{ selected.description }}</div>
          <div class="col-span-2"><span class="text-gray-500">影响字段:</span> {{ selected.affected_fields || '无' }}</div>
        </div>
        <div class="flex gap-2">
          <button v-if="selected.status !== 'resolved'" class="btn-primary text-sm" @click="resolveIssue(selected.issue_id)"><CheckCircle2 class="w-4 h-4 mr-1" />标记已解决</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">上报数据质量问题</h2>
        <div class="space-y-3">
          <input v-model="createForm.issue_type" placeholder="问题类型" class="input-field" />
          <input v-model="createForm.source" placeholder="数据来源" class="input-field" />
          <input v-model="createForm.patient_id" placeholder="关联患者ID (可选)" class="input-field" />
          <textarea v-model="createForm.description" placeholder="问题描述" class="input-field" rows="3"></textarea>
          <select v-model="createForm.severity" class="input-field">
            <option value="critical">危急</option>
            <option value="high">高</option>
            <option value="medium">中</option>
            <option value="low">低</option>
          </select>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createIssue" class="btn-primary">上报</button>
        </div>
      </div>
    </div>
  </div>
</template>
