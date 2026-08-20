<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { FileText, RefreshCw, XCircle } from 'lucide-vue-next'
import { consultationApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const consultations = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const timeline = ref<any[]>([])
const showCreateModal = ref(false)
const createForm = ref({ patient_id: '', encounter_id: '', patient_name: '', severity: 'emergency', reason: '', target_dept: '', target_dept_name: '' })

const statusColors: Record<string, string> = { pending: '#f59e0b', accepted: '#3b82f6', in_progress: '#8b5cf6', completed: '#22c55e', rejected: '#ef4444', cancelled: '#6b7280' }

const activeConsultations = computed(() => (consultations.value || []).filter(c => !['completed', 'rejected', 'cancelled'].includes(c.status)))

async function loadData() {
  loading.value = true; error.value = null
  try { consultations.value = (await consultationApi.list()).consultations; stats.value = await consultationApi.getStats() } catch (e: any) { error.value = e.message } finally { loading.value = false }
}
async function viewDetail(id: string) { selected.value = await consultationApi.get(id); timeline.value = (await consultationApi.getTimeline(id)).entries }
async function transitionStatus(target: string, note = '') {
  if (!selected.value) return
  selected.value = await consultationApi.transition(selected.value.consultation_id, { target_status: target, expected_version: selected.value.version, note })
  timeline.value = (await consultationApi.getTimeline(selected.value.consultation_id)).entries
  await loadData()
}
async function createConsultation() {
  await consultationApi.create(createForm.value); showCreateModal.value = false; await loadData()
}
onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><FileText class="w-6 h-6" /> 危急会诊</h1>
      <div class="flex gap-2">
        <button @click="loadData" class="btn-secondary"><RefreshCw class="w-4 h-4" /></button>
        <button @click="showCreateModal = true" class="btn-primary">新建会诊</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">活跃会诊</div><div class="stat-value text-amber-600">{{ stats.active_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">待响应</div><div class="stat-value text-blue-600">{{ stats.pending_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">会诊中</div><div class="stat-value text-purple-600">{{ stats.in_progress_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已完成</div><div class="stat-value text-green-600">{{ stats.completed_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" @retry="loadData" />
    <EmptyState v-else-if="activeConsultations.length === 0" message="暂无活跃会诊" />

    <div v-else class="space-y-3">
      <div v-for="c in activeConsultations" :key="c.consultation_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(c.consultation_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ c.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ c.bed_code }}</span></div>
            <div class="text-sm text-gray-500">{{ c.reason || '无原因' }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[c.status] }">{{ c.status_label }}</span>
            <span class="px-2 py-1 rounded text-xs" :class="c.severity === 'emergency' ? 'bg-red-100 text-red-700' : 'bg-yellow-100 text-yellow-700'">{{ c.severity }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[700px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">会诊详情</h2>
          <button @click="selected = null"><XCircle class="w-5 h-5" /></button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">床位:</span> {{ selected.bed_code }}</div>
          <div><span class="text-gray-500">诊断:</span> {{ selected.diagnosis }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label }}</span></div>
          <div><span class="text-gray-500">目标科室:</span> {{ selected.target_dept_name }}</div>
          <div><span class="text-gray-500">原因:</span> {{ selected.reason }}</div>
        </div>
        <div v-if="selected.status === 'pending'" class="flex gap-2 mb-4">
          <button @click="transitionStatus('accepted', '已接受')" class="btn-primary">接受</button>
          <button @click="transitionStatus('rejected', '拒绝')" class="btn-danger">拒绝</button>
        </div>
        <div v-if="selected.status === 'accepted'" class="flex gap-2 mb-4">
          <button @click="transitionStatus('in_progress', '开始会诊')" class="btn-primary">开始会诊</button>
        </div>
        <div v-if="selected.status === 'in_progress'" class="flex gap-2 mb-4">
          <button @click="transitionStatus('completed', '会诊完成')" class="btn-primary">完成</button>
        </div>
        <h3 class="font-semibold mb-2">时间轴</h3>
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
        <h2 class="text-xl font-bold mb-4">新建会诊</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <select v-model="createForm.severity" class="input-field"><option value="emergency">紧急</option><option value="urgent">急</option><option value="routine">常规</option></select>
          <textarea v-model="createForm.reason" placeholder="会诊原因" class="input-field" rows="3"></textarea>
          <input v-model="createForm.target_dept" placeholder="目标科室代码" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createConsultation" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
