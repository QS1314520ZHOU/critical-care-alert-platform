<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { TestTube, RefreshCw, Plus } from 'lucide-vue-next'
import { tdmApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const records = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterDrug = ref('')

const createForm = ref({
  patient_id: '',
  encounter_id: '',
  patient_name: '',
  drug_name: '',
  drug_code: '',
  dose: '',
  route: 'iv',
  concentration: '',
  sample_time: '',
  result_value: '',
  result_unit: '',
  therapeutic_range_low: '',
  therapeutic_range_high: ''
})

const statusColors: Record<string, string> = {
  pending: '#f59e0b',
  in_range: '#22c55e',
  below_therapeutic: '#3b82f6',
  above_therapeutic: '#ef4444',
  critical: '#ef4444'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterDrug.value) params.drug = filterDrug.value
    const data = await tdmApi.list(params)
    records.value = data.records || []
    stats.value = await tdmApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await tdmApi.get(id) } catch { selected.value = null }
}

async function createRecord() {
  try {
    await tdmApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><TestTube class="w-6 h-6" /> 治疗药物监测 (TDM)</h1>
      <div class="flex gap-2">
        <input v-model="filterDrug" placeholder="药物名称筛选" class="input-field text-sm w-40" @change="loadData" />
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />录入监测</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">监测总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">治疗窗内</div><div class="stat-value text-green-600">{{ stats.in_range_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">低于治疗窗</div><div class="stat-value text-blue-600">{{ stats.below_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">高于治疗窗</div><div class="stat-value text-red-600">{{ stats.above_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="records.length === 0" title="暂无TDM记录" description="尚未录入治疗药物监测数据" />

    <div v-else class="space-y-3">
      <div v-for="r in records" :key="r.record_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(r.record_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ r.patient_name || '未知患者' }} <span class="text-sm text-gray-500">· {{ r.drug_name }}</span></div>
            <div class="text-sm text-gray-500">浓度: {{ r.result_value }} {{ r.result_unit }} (治疗窗: {{ r.therapeutic_range_low }}-{{ r.therapeutic_range_high }})</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[r.status] || '#6b7280' }">{{ r.status_label || r.status }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">TDM详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">药物:</span> {{ selected.drug_name }}</div>
          <div><span class="text-gray-500">剂量:</span> {{ selected.dose }}</div>
          <div><span class="text-gray-500">给药途径:</span> {{ selected.route }}</div>
          <div><span class="text-gray-500">采样时间:</span> {{ selected.sample_time }}</div>
          <div><span class="text-gray-500">血药浓度:</span> {{ selected.result_value }} {{ selected.result_unit }}</div>
          <div><span class="text-gray-500">治疗窗:</span> {{ selected.therapeutic_range_low }} - {{ selected.therapeutic_range_high }} {{ selected.result_unit }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status }}</span></div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[550px]">
        <h2 class="text-xl font-bold mb-4">录入TDM监测</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <input v-model="createForm.drug_name" placeholder="药物名称" class="input-field" />
          <input v-model="createForm.dose" placeholder="剂量" class="input-field" />
          <select v-model="createForm.route" class="input-field">
            <option value="iv">静脉注射</option>
            <option value="po">口服</option>
            <option value="im">肌肉注射</option>
          </select>
          <input v-model="createForm.result_value" placeholder="血药浓度" class="input-field" />
          <input v-model="createForm.result_unit" placeholder="单位" class="input-field" />
          <div class="grid grid-cols-2 gap-3">
            <input v-model="createForm.therapeutic_range_low" placeholder="治疗窗下限" class="input-field" />
            <input v-model="createForm.therapeutic_range_high" placeholder="治疗窗上限" class="input-field" />
          </div>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createRecord" class="btn-primary">录入</button>
        </div>
      </div>
    </div>
  </div>
</template>
