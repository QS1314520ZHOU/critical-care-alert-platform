<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Box, RefreshCw, Plus, Play, Square } from 'lucide-vue-next'
import { digitalTwinApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const simulations = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterStatus = ref('')

const createForm = ref({
  patient_id: '',
  simulation_type: '',
  model_name: '',
  model_version: '',
  parameters: '',
  description: ''
})

const statusColors: Record<string, string> = {
  created: '#6b7280',
  running: '#3b82f6',
  completed: '#22c55e',
  failed: '#ef4444',
  stopped: '#f59e0b'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await digitalTwinApi.list(params)
    simulations.value = data.simulations || []
    stats.value = await digitalTwinApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await digitalTwinApi.get(id) } catch { selected.value = null }
}

async function startSimulation(id: string) {
  try {
    await digitalTwinApi.start(id)
    await viewDetail(id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '启动失败') }
}

async function stopSimulation(id: string) {
  try {
    await digitalTwinApi.stop(id)
    await viewDetail(id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '停止失败') }
}

async function createSimulation() {
  try {
    await digitalTwinApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Box class="w-6 h-6" /> 数字孪生仿真 <span class="text-xs bg-yellow-100 text-yellow-700 px-2 py-0.5 rounded ml-2">研究仿真</span></h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="created">已创建</option>
          <option value="running">运行中</option>
          <option value="completed">已完成</option>
          <option value="failed">已失败</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建仿真</button>
      </div>
    </div>

    <div class="bg-yellow-50 border border-yellow-200 rounded-lg p-3 text-sm text-yellow-800">
      ⚠️ 数字孪生模块仅限科研仿真研究环境使用，不连接任何真实治疗设备。所有输出均为模拟结果。
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">仿真总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">运行中</div><div class="stat-value text-blue-600">{{ stats.running_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已完成</div><div class="stat-value text-green-600">{{ stats.completed_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已失败</div><div class="stat-value text-red-600">{{ stats.failed_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="simulations.length === 0" title="暂无仿真记录" description="尚未创建数字孪生仿真" />

    <div v-else class="space-y-3">
      <div v-for="s in simulations" :key="s.simulation_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(s.simulation_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ s.simulation_type || '未知仿真' }} <span class="text-sm text-gray-500">· {{ s.model_name }}</span></div>
            <div class="text-sm text-gray-500">{{ s.description || '无描述' }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[s.status] }">{{ s.status_label || s.status }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">仿真详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">仿真类型:</span> {{ selected.simulation_type }}</div>
          <div><span class="text-gray-500">模型:</span> {{ selected.model_name }} v{{ selected.model_version }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status }}</span></div>
          <div class="col-span-2"><span class="text-gray-500">描述:</span> {{ selected.description || '无' }}</div>
          <div class="col-span-2"><span class="text-gray-500">参数:</span> {{ selected.parameters || '默认' }}</div>
        </div>
        <div class="flex gap-2">
          <button v-if="selected.status === 'created'" class="btn-primary text-sm" @click="startSimulation(selected.simulation_id)"><Play class="w-4 h-4 mr-1" />启动仿真</button>
          <button v-if="selected.status === 'running'" class="btn-danger text-sm" @click="stopSimulation(selected.simulation_id)"><Square class="w-4 h-4 mr-1" />停止仿真</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">新建数字孪生仿真</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="关联患者ID (可选)" class="input-field" />
          <input v-model="createForm.simulation_type" placeholder="仿真类型" class="input-field" />
          <input v-model="createForm.model_name" placeholder="模型名称" class="input-field" />
          <input v-model="createForm.model_version" placeholder="模型版本" class="input-field" />
          <textarea v-model="createForm.parameters" placeholder="仿真参数 (JSON)" class="input-field" rows="3"></textarea>
          <textarea v-model="createForm.description" placeholder="描述" class="input-field" rows="2"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createSimulation" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
