<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { Scissors, RefreshCw, Plus } from 'lucide-vue-next'
import { perioperativeApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const surgeries = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const timeline = ref<any[]>([])
const showCreateModal = ref(false)
const filterStatus = ref('')

const createForm = ref({
  patient_id: '',
  encounter_id: '',
  patient_name: '',
  surgery_type: '',
  surgery_name: '',
  scheduled_date: '',
  surgeon_name: '',
  anesthesia_type: 'general',
  severity: 'elective',
  dept_code: ''
})

const statusColors: Record<string, string> = {
  scheduled: '#3b82f6',
  pre_op: '#8b5cf6',
  intra_op: '#f59e0b',
  post_op: '#10b981',
  completed: '#22c55e',
  cancelled: '#6b7280'
}

const activeSurgeries = computed(() =>
  (surgeries.value || []).filter(s => !['completed', 'cancelled'].includes(s.status))
)

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await perioperativeApi.list(params)
    surgeries.value = data.surgeries || []
    stats.value = await perioperativeApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try {
    selected.value = await perioperativeApi.get(id)
    timeline.value = (await perioperativeApi.getTimeline(id)).entries || []
  } catch { selected.value = null }
}

async function transitionStatus(target: string, note = '') {
  if (!selected.value) return
  try {
    await perioperativeApi.transition(selected.value.surgery_id, { target_status: target, expected_version: selected.value.version, note })
    await viewDetail(selected.value.surgery_id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

async function createSurgery() {
  try {
    await perioperativeApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Scissors class="w-6 h-6" /> 围术期管理</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="scheduled">已排期</option>
          <option value="pre_op">术前</option>
          <option value="intra_op">术中</option>
          <option value="post_op">术后</option>
          <option value="completed">已完成</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建手术</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">总手术</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">术中</div><div class="stat-value text-amber-600">{{ stats.intra_op_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">术后</div><div class="stat-value text-green-600">{{ stats.post_op_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已排期</div><div class="stat-value text-blue-600">{{ stats.scheduled_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="activeSurgeries.length === 0" title="暂无进行中的手术" description="当前没有进行中的围术期记录" />

    <div v-else class="space-y-3">
      <div v-for="s in activeSurgeries" :key="s.surgery_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(s.surgery_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ s.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ s.surgery_name }}</span></div>
            <div class="text-sm text-gray-500">{{ s.surgeon_name }} · {{ s.scheduled_date }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[s.status] }">{{ s.status_label || s.status }}</span>
            <span class="px-2 py-1 rounded text-xs" :class="s.severity === 'emergency' ? 'bg-red-100 text-red-700' : 'bg-blue-100 text-blue-700'">{{ s.severity }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">手术详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">手术:</span> {{ selected.surgery_name }}</div>
          <div><span class="text-gray-500">主刀:</span> {{ selected.surgeon_name }}</div>
          <div><span class="text-gray-500">麻醉:</span> {{ selected.anesthesia_type }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label || selected.status }}</span></div>
          <div><span class="text-gray-500">排期:</span> {{ selected.scheduled_date }}</div>
        </div>
        <div class="flex gap-2 mb-4">
          <button v-if="selected.status === 'scheduled'" class="btn-primary text-sm" @click="transitionStatus('pre_op', '进入术前准备')">术前准备</button>
          <button v-if="selected.status === 'pre_op'" class="btn-primary text-sm" @click="transitionStatus('intra_op', '开始手术')">开始手术</button>
          <button v-if="selected.status === 'intra_op'" class="btn-primary text-sm" @click="transitionStatus('post_op', '手术结束')">手术结束</button>
          <button v-if="selected.status === 'post_op'" class="btn-primary text-sm" @click="transitionStatus('completed', '术后恢复完成')">完成</button>
        </div>
        <h3 class="font-semibold mb-2">手术时间轴</h3>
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
        <h2 class="text-xl font-bold mb-4">新建手术记录</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <input v-model="createForm.surgery_name" placeholder="手术名称" class="input-field" />
          <input v-model="createForm.surgeon_name" placeholder="主刀医生" class="input-field" />
          <input v-model="createForm.scheduled_date" type="datetime-local" class="input-field" />
          <select v-model="createForm.anesthesia_type" class="input-field">
            <option value="general">全身麻醉</option>
            <option value="regional">区域麻醉</option>
            <option value="local">局部麻醉</option>
          </select>
          <select v-model="createForm.severity" class="input-field">
            <option value="elective">择期</option>
            <option value="urgent">急症</option>
            <option value="emergency">急诊</option>
          </select>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createSurgery" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
