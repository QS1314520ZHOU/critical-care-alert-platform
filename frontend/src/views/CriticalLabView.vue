<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { FlaskConical, RefreshCw, CheckCircle2 } from 'lucide-vue-next'
import { criticalLabApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const records = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const filterStatus = ref('')

const statusColors: Record<string, string> = {
  pending: '#ef4444',
  acknowledged: '#f59e0b',
  reviewed: '#3b82f6',
  resolved: '#22c55e'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await criticalLabApi.list(params)
    records.value = data.records || []
    stats.value = await criticalLabApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await criticalLabApi.get(id) } catch { selected.value = null }
}

async function acknowledgeRecord(id: string) {
  try {
    await criticalLabApi.acknowledge(id, { acknowledged: true })
    await viewDetail(id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

async function resolveRecord(id: string) {
  try {
    await criticalLabApi.resolve(id, { resolved: true, resolution_note: '已处理' })
    await viewDetail(id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><FlaskConical class="w-6 h-6" /> 检验危急值</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="pending">待确认</option>
          <option value="acknowledged">已确认</option>
          <option value="reviewed">已查看</option>
          <option value="resolved">已解决</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">危急值总数</div><div class="stat-value text-red-600">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">待确认</div><div class="stat-value text-red-600">{{ stats.pending_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已确认</div><div class="stat-value text-amber-600">{{ stats.acknowledged_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已解决</div><div class="stat-value text-green-600">{{ stats.resolved_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="records.length === 0" title="暂无危急值记录" description="当前没有检验危急值记录" />

    <div v-else class="space-y-3">
      <div v-for="r in records" :key="r.record_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(r.record_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ r.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ r.lab_test_name }}</span></div>
            <div class="text-sm text-gray-500">{{ r.result_value }} {{ r.result_unit }} (参考范围: {{ r.reference_range }})</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[r.status] }">{{ r.status_label || r.status }}</span>
            <span class="px-2 py-1 rounded text-xs font-bold" :class="r.is_critical_high ? 'bg-red-100 text-red-700' : 'bg-blue-100 text-blue-700'">{{ r.is_critical_high ? '偏高' : '偏低' }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">危急值详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">检验项目:</span> {{ selected.lab_test_name }}</div>
          <div><span class="text-gray-500">结果:</span> <span class="font-bold text-red-600">{{ selected.result_value }} {{ selected.result_unit }}</span></div>
          <div><span class="text-gray-500">参考范围:</span> {{ selected.reference_range }}</div>
          <div><span class="text-gray-500">报告时间:</span> {{ selected.reported_at }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label || selected.status }}</span></div>
        </div>
        <div class="flex gap-2">
          <button v-if="selected.status === 'pending'" class="btn-primary text-sm" @click="acknowledgeRecord(selected.record_id)"><CheckCircle2 class="w-4 h-4 mr-1" />确认接收</button>
          <button v-if="selected.status !== 'resolved'" class="btn-secondary text-sm" @click="resolveRecord(selected.record_id)">标记已解决</button>
        </div>
      </div>
    </div>
  </div>
</template>
