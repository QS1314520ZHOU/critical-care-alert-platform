<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Ambulance, RefreshCw, Plus } from 'lucide-vue-next'
import { prehospitalApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const cases = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const timeline = ref<any[]>([])
const showCreateModal = ref(false)
const filterStatus = ref('')

const createForm = ref({
  patient_name: '',
  incident_type: '',
  severity: 'high',
  location: '',
  dispatch_time: '',
  arrival_time: '',
  notes: ''
})

const statusColors: Record<string, string> = {
  dispatched: '#3b82f6',
  en_route: '#8b5cf6',
  on_scene: '#f59e0b',
  transporting: '#10b981',
  arrived: '#22c55e',
  completed: '#6b7280'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await prehospitalApi.list(params)
    cases.value = data.cases || []
    stats.value = await prehospitalApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try {
    selected.value = await prehospitalApi.get(id)
    timeline.value = (await prehospitalApi.getTimeline(id)).entries || []
  } catch { selected.value = null }
}

async function transitionStatus(target: string, note = '') {
  if (!selected.value) return
  try {
    await prehospitalApi.transition(selected.value.case_id, { target_status: target, expected_version: selected.value.version, note })
    await viewDetail(selected.value.case_id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

async function createCase() {
  try {
    await prehospitalApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Ambulance class="w-6 h-6" /> 院前急救</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="dispatched">已调度</option>
          <option value="en_route">在途中</option>
          <option value="on_scene">到达现场</option>
          <option value="transporting">转运中</option>
          <option value="arrived">已到达</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建急救</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">总病例</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">转运中</div><div class="stat-value text-amber-600">{{ stats.transporting_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已到达</div><div class="stat-value text-green-600">{{ stats.arrived_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">待调度</div><div class="stat-value text-blue-600">{{ stats.pending_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="cases.length === 0" title="暂无院前急救病例" description="当前没有进行中的急救病例" />

    <div v-else class="space-y-3">
      <div v-for="c in cases" :key="c.case_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(c.case_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ c.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ c.incident_type }}</span></div>
            <div class="text-sm text-gray-500">{{ c.location }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[c.status] }">{{ c.status_label || c.status }}</span>
            <span class="px-2 py-1 rounded text-xs" :class="c.severity === 'critical' ? 'bg-red-100 text-red-700' : 'bg-yellow-100 text-yellow-700'">{{ c.severity }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">急救详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">事件类型:</span> {{ selected.incident_type }}</div>
          <div><span class="text-gray-500">地点:</span> {{ selected.location }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label || selected.status }}</span></div>
          <div><span class="text-gray-500">调度时间:</span> {{ selected.dispatch_time }}</div>
          <div><span class="text-gray-500">到达时间:</span> {{ selected.arrival_time || '未到达' }}</div>
        </div>
        <div class="flex gap-2 mb-4">
          <button v-if="selected.status === 'dispatched'" class="btn-primary text-sm" @click="transitionStatus('en_route', '出发')">出发</button>
          <button v-if="selected.status === 'en_route'" class="btn-primary text-sm" @click="transitionStatus('on_scene', '到达现场')">到达现场</button>
          <button v-if="selected.status === 'on_scene'" class="btn-primary text-sm" @click="transitionStatus('transporting', '开始转运')">开始转运</button>
          <button v-if="selected.status === 'transporting'" class="btn-primary text-sm" @click="transitionStatus('arrived', '到达医院')">到达医院</button>
        </div>
        <h3 class="font-semibold mb-2">急救时间轴</h3>
        <div class="space-y-2">
          <div v-for="e in timeline" :key="e.entry_id" class="flex gap-3 text-sm">
            <div class="text-gray-400 w-32 shrink-0">{{ new Date(e.timestamp).toLocaleString() }}</div>
            <div class="font-medium w-20 shrink-0">{{ e.status }}</div>
            <div>{{ e.note }}</div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">新建急救记录</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <input v-model="createForm.incident_type" placeholder="事件类型" class="input-field" />
          <input v-model="createForm.location" placeholder="事件地点" class="input-field" />
          <select v-model="createForm.severity" class="input-field">
            <option value="critical">危急</option>
            <option value="high">高</option>
            <option value="medium">中</option>
            <option value="low">低</option>
          </select>
          <textarea v-model="createForm.notes" placeholder="备注" class="input-field" rows="3"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createCase" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
