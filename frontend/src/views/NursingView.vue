<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ClipboardList, RefreshCw, Plus, CheckCircle2 } from 'lucide-vue-next'
import { nursingApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const assessments = ref<any[]>([])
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
  assessment_type: 'nursing_admission',
  dept_code: '',
  ward_code: '',
  notes: ''
})

const statusColors: Record<string, string> = {
  draft: '#6b7280',
  in_progress: '#f59e0b',
  completed: '#22c55e'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await nursingApi.list(params)
    assessments.value = data.assessments || []
    stats.value = await nursingApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try {
    selected.value = await nursingApi.get(id)
  } catch { selected.value = null }
}

async function createAssessment() {
  try {
    await nursingApi.create(createForm.value)
    showCreateModal.value = false
    createForm.value = { patient_id: '', encounter_id: '', patient_name: '', assessment_type: 'nursing_admission', dept_code: '', ward_code: '', notes: '' }
    await loadData()
  } catch (e: any) {
    alert(e?.detail || '创建失败')
  }
}

async function completeAssessment(id: string) {
  try {
    await nursingApi.complete(id, { completed: true, notes: '评估完成' })
    await viewDetail(id)
    await loadData()
  } catch (e: any) {
    alert(e?.detail || '操作失败')
  }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><ClipboardList class="w-6 h-6" /> 护理评估</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="in_progress">进行中</option>
          <option value="completed">已完成</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建评估</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">总评估数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">进行中</div><div class="stat-value text-amber-600">{{ stats.in_progress_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已完成</div><div class="stat-value text-green-600">{{ stats.completed_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">草稿</div><div class="stat-value text-gray-500">{{ stats.draft_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="assessments.length === 0" title="暂无护理评估" description="当前没有符合条件的护理评估记录" />

    <div v-else class="space-y-3">
      <div v-for="a in assessments" :key="a.assessment_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(a.assessment_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ a.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ a.ward_code }}</span></div>
            <div class="text-sm text-gray-500">{{ a.assessment_type_label || a.assessment_type }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[a.status] || '#6b7280' }">{{ a.status_label || a.status }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Detail Modal -->
    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">评估详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">病区:</span> {{ selected.ward_code }}</div>
          <div><span class="text-gray-500">评估类型:</span> {{ selected.assessment_type_label || selected.assessment_type }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label || selected.status }}</span></div>
          <div class="col-span-2"><span class="text-gray-500">备注:</span> {{ selected.notes || '无' }}</div>
        </div>
        <div v-if="selected.status !== 'completed'" class="flex gap-2">
          <button class="btn-primary" @click="completeAssessment(selected.assessment_id)"><CheckCircle2 class="w-4 h-4 mr-1" />完成评估</button>
        </div>
      </div>
    </div>

    <!-- Create Modal -->
    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">新建护理评估</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <select v-model="createForm.assessment_type" class="input-field">
            <option value="nursing_admission">入院护理评估</option>
            <option value="nursing_daily">日常护理评估</option>
            <option value="fall_risk">跌倒风险评估</option>
            <option value="pressure_ulcer">压疮风险评估</option>
            <option value="pain_assessment">疼痛评估</option>
          </select>
          <input v-model="createForm.dept_code" placeholder="科室代码" class="input-field" />
          <input v-model="createForm.ward_code" placeholder="病区代码" class="input-field" />
          <textarea v-model="createForm.notes" placeholder="评估备注" class="input-field" rows="3"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createAssessment" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
