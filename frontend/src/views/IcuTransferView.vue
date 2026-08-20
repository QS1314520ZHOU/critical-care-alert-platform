<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { ArrowRightLeft, RefreshCw, XCircle } from 'lucide-vue-next'
import { icuTransferApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const transfers = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const timeline = ref<any[]>([])
const showCreateModal = ref(false)
const createForm = ref({ patient_id: '', encounter_id: '', patient_name: '', transfer_type: 'emergency', reason: '', target_icu_code: '', target_icu_name: '' })

const statusColors: Record<string, string> = { requested: '#f59e0b', approved: '#3b82f6', preparing: '#8b5cf6', transferring: '#f97316', arrived: '#10b981', admitted: '#22c55e', rejected: '#ef4444', cancelled: '#6b7280' }

const activeTransfers = computed(() => (transfers.value || []).filter(t => !['admitted', 'rejected', 'cancelled'].includes(t.status)))

async function loadData() {
  loading.value = true; error.value = null
  try { transfers.value = (await icuTransferApi.list()).transfers; stats.value = await icuTransferApi.getStats() } catch (e: any) { error.value = e.message } finally { loading.value = false }
}
async function viewDetail(id: string) { selected.value = await icuTransferApi.get(id); timeline.value = (await icuTransferApi.getTimeline(id)).entries }
async function transitionStatus(target: string, note = '') {
  if (!selected.value) return
  selected.value = await icuTransferApi.transition(selected.value.transfer_id, { target_status: target, expected_version: selected.value.version, note })
  timeline.value = (await icuTransferApi.getTimeline(selected.value.transfer_id)).entries
  await loadData()
}
async function createTransfer() { await icuTransferApi.create(createForm.value); showCreateModal.value = false; await loadData() }
onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><ArrowRightLeft class="w-6 h-6" /> ICU 转入协同</h1>
      <div class="flex gap-2">
        <button @click="loadData" class="btn-secondary"><RefreshCw class="w-4 h-4" /></button>
        <button @click="showCreateModal = true" class="btn-primary">新建转入申请</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">活跃申请</div><div class="stat-value text-amber-600">{{ stats.active_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已批准</div><div class="stat-value text-blue-600">{{ stats.approved_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">转运中</div><div class="stat-value text-orange-600">{{ stats.transferring_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已入科</div><div class="stat-value text-green-600">{{ stats.admitted_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" @retry="loadData" />
    <EmptyState v-else-if="activeTransfers.length === 0" message="暂无活跃转入申请" />

    <div v-else class="space-y-3">
      <div v-for="t in activeTransfers" :key="t.transfer_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(t.transfer_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ t.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ t.bed_code }} → {{ t.target_icu_name }}</span></div>
            <div class="text-sm text-gray-500">{{ t.reason || '无原因' }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[t.status] }">{{ t.status_label }}</span>
            <span class="px-2 py-1 rounded text-xs" :class="t.priority === 'critical' ? 'bg-red-100 text-red-700' : 'bg-yellow-100 text-yellow-700'">{{ t.priority }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[700px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">转入详情</h2>
          <button @click="selected = null"><XCircle class="w-5 h-5" /></button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">当前床位:</span> {{ selected.bed_code }}</div>
          <div><span class="text-gray-500">目标 ICU:</span> {{ selected.target_icu_name }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label }}</span></div>
          <div><span class="text-gray-500">类型:</span> {{ selected.transfer_type }}</div>
          <div><span class="text-gray-500">原因:</span> {{ selected.reason }}</div>
        </div>
        <div class="flex gap-2 mb-4">
          <button v-if="selected.status === 'requested'" @click="transitionStatus('approved', '已批准')" class="btn-primary">批准</button>
          <button v-if="selected.status === 'requested'" @click="transitionStatus('rejected', '拒绝')" class="btn-danger">拒绝</button>
          <button v-if="selected.status === 'approved'" @click="transitionStatus('preparing', '准备中')" class="btn-primary">开始准备</button>
          <button v-if="selected.status === 'preparing'" @click="transitionStatus('transferring', '转运中')" class="btn-primary">开始转运</button>
          <button v-if="selected.status === 'transferring'" @click="transitionStatus('arrived', '已到达')" class="btn-primary">已到达</button>
          <button v-if="selected.status === 'arrived'" @click="transitionStatus('admitted', '已入科')" class="btn-primary">确认入科</button>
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
        <h2 class="text-xl font-bold mb-4">新建 ICU 转入申请</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <select v-model="createForm.transfer_type" class="input-field"><option value="emergency">紧急</option><option value="urgent">急诊</option><option value="scheduled">计划</option></select>
          <textarea v-model="createForm.reason" placeholder="转入原因" class="input-field" rows="3"></textarea>
          <input v-model="createForm.target_icu_code" placeholder="目标ICU代码" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createTransfer" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
