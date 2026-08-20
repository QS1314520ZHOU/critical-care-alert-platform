<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Bug, RefreshCw, Plus } from 'lucide-vue-next'
import { infectionApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const cases = ref<any[]>([])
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
  infection_type: '',
  site: '',
  pathogen: '',
  detection_method: '',
  dept_code: '',
  notes: ''
})

const statusColors: Record<string, string> = {
  suspected: '#f59e0b',
  confirmed: '#ef4444',
  treating: '#3b82f6',
  resolved: '#22c55e',
  reported: '#8b5cf6'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await infectionApi.list(params)
    cases.value = data.cases || []
    stats.value = await infectionApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await infectionApi.get(id) } catch { selected.value = null }
}

async function transitionStatus(target: string, note = '') {
  if (!selected.value) return
  try {
    await infectionApi.transition(selected.value.case_id, { target_status: target, expected_version: selected.value.version, note })
    await viewDetail(selected.value.case_id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

async function createCase() {
  try {
    await infectionApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Bug class="w-6 h-6" /> 医院感染监测</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="suspected">疑似</option>
          <option value="confirmed">确诊</option>
          <option value="treating">治疗中</option>
          <option value="resolved">已解决</option>
          <option value="reported">已上报</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />上报感染</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">感染总数</div><div class="stat-value text-red-600">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">疑似</div><div class="stat-value text-amber-600">{{ stats.suspected_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">确诊</div><div class="stat-value text-red-600">{{ stats.confirmed_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已上报</div><div class="stat-value text-purple-600">{{ stats.reported_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="cases.length === 0" title="暂无感染记录" description="当前没有医院感染监测记录" />

    <div v-else class="space-y-3">
      <div v-for="c in cases" :key="c.case_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(c.case_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ c.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ c.infection_type }}</span></div>
            <div class="text-sm text-gray-500">{{ c.site }} · {{ c.pathogen || '病原体待查' }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[c.status] }">{{ c.status_label || c.status }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">感染详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">感染类型:</span> {{ selected.infection_type }}</div>
          <div><span class="text-gray-500">感染部位:</span> {{ selected.site }}</div>
          <div><span class="text-gray-500">病原体:</span> {{ selected.pathogen || '待查' }}</div>
          <div><span class="text-gray-500">检测方法:</span> {{ selected.detection_method }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label || selected.status }}</span></div>
        </div>
        <div class="flex gap-2">
          <button v-if="selected.status === 'suspected'" class="btn-primary text-sm" @click="transitionStatus('confirmed', '确诊')">确诊</button>
          <button v-if="selected.status === 'confirmed'" class="btn-primary text-sm" @click="transitionStatus('treating', '开始治疗')">开始治疗</button>
          <button v-if="selected.status === 'treating'" class="btn-primary text-sm" @click="transitionStatus('resolved', '感染已解决')">解决</button>
          <button v-if="['confirmed', 'treating'].includes(selected.status)" class="btn-secondary text-sm" @click="transitionStatus('reported', '上报院感科')">上报</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">上报医院感染</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <input v-model="createForm.infection_type" placeholder="感染类型" class="input-field" />
          <input v-model="createForm.site" placeholder="感染部位" class="input-field" />
          <input v-model="createForm.pathogen" placeholder="病原体" class="input-field" />
          <input v-model="createForm.detection_method" placeholder="检测方法" class="input-field" />
          <textarea v-model="createForm.notes" placeholder="备注" class="input-field" rows="2"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createCase" class="btn-primary">上报</button>
        </div>
      </div>
    </div>
  </div>
</template>
