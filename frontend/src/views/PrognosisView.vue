<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { TrendingUp, RefreshCw, Plus } from 'lucide-vue-next'
import { prognosisApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const records = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterStatus = ref('')

const createForm = ref({
  patient_id: '',
  encounter_id: '',
  patient_name: '',
  prognosis_type: '',
  predicted_outcome: '',
  risk_score: 0,
  confidence_level: '',
  notes: '',
  follow_up_date: ''
})

const statusColors: Record<string, string> = {
  pending_assessment: '#f59e0b',
  assessed: '#3b82f6',
  following: '#8b5cf6',
  completed: '#22c55e'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await prognosisApi.list(params)
    records.value = data.records || []
    stats.value = await prognosisApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await prognosisApi.get(id) } catch { selected.value = null }
}

async function createRecord() {
  try {
    await prognosisApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><TrendingUp class="w-6 h-6" /> 预后分析与随访</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="pending_assessment">待评估</option>
          <option value="assessed">已评估</option>
          <option value="following">随访中</option>
          <option value="completed">已完成</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建预后记录</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">预后记录总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">待评估</div><div class="stat-value text-amber-600">{{ stats.pending_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">随访中</div><div class="stat-value text-purple-600">{{ stats.following_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已完成</div><div class="stat-value text-green-600">{{ stats.completed_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="records.length === 0" title="暂无预后记录" description="尚未创建预后分析记录" />

    <div v-else class="space-y-3">
      <div v-for="r in records" :key="r.record_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(r.record_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ r.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ r.prognosis_type }}</span></div>
            <div class="text-sm text-gray-500">预测: {{ r.predicted_outcome }} · 评分: {{ r.risk_score }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[r.status] || '#6b7280' }">{{ r.status_label || r.status }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">预后详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">预后类型:</span> {{ selected.prognosis_type }}</div>
          <div><span class="text-gray-500">预测结果:</span> {{ selected.predicted_outcome }}</div>
          <div><span class="text-gray-500">风险评分:</span> {{ selected.risk_score }}</div>
          <div><span class="text-gray-500">置信度:</span> {{ selected.confidence_level }}</div>
          <div><span class="text-gray-500">随访日期:</span> {{ selected.follow_up_date || '未设置' }}</div>
          <div class="col-span-2"><span class="text-gray-500">备注:</span> {{ selected.notes || '无' }}</div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">新建预后记录</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <input v-model="createForm.prognosis_type" placeholder="预后类型" class="input-field" />
          <input v-model="createForm.predicted_outcome" placeholder="预测结果" class="input-field" />
          <input v-model.number="createForm.risk_score" type="number" placeholder="风险评分" class="input-field" />
          <select v-model="createForm.confidence_level" class="input-field">
            <option value="high">高</option>
            <option value="moderate">中</option>
            <option value="low">低</option>
          </select>
          <input v-model="createForm.follow_up_date" type="date" class="input-field" />
          <textarea v-model="createForm.notes" placeholder="备注" class="input-field" rows="2"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createRecord" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
