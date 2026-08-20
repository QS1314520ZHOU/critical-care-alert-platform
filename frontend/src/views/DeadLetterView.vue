<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { MailX, RefreshCw, RotateCcw } from 'lucide-vue-next'
import { deadLetterApi } from '../api'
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
  pending_retry: '#f59e0b',
  dismissed: '#6b7280',
  resolved: '#22c55e',
  failed: '#ef4444'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await deadLetterApi.list(params)
    records.value = data.records || []
    stats.value = await deadLetterApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await deadLetterApi.get(id) } catch { selected.value = null }
}

async function retryMessage(id: string) {
  try {
    await deadLetterApi.retry(id)
    await viewDetail(id)
    await loadData()
  } catch (e: any) { alert(e?.detail || '重试失败') }
}

async function dismissMessage(id: string) {
  try {
    await deadLetterApi.dismiss(id, { reason: '手动忽略' })
    selected.value = null
    await loadData()
  } catch (e: any) { alert(e?.detail || '操作失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><MailX class="w-6 h-6" /> 死信队列</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="pending_retry">待重试</option>
          <option value="failed">已失败</option>
          <option value="dismissed">已忽略</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">死信总数</div><div class="stat-value text-red-600">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">待重试</div><div class="stat-value text-amber-600">{{ stats.pending_retry_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已解决</div><div class="stat-value text-green-600">{{ stats.resolved_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已忽略</div><div class="stat-value text-gray-500">{{ stats.dismissed_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="records.length === 0" title="死信队列为空" description="没有未处理的死信消息" />

    <div v-else class="space-y-3">
      <div v-for="r in records" :key="r.record_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(r.record_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold text-sm">{{ r.message_type || '未知消息类型' }}</div>
            <div class="text-xs text-gray-500 mt-1">来源: {{ r.source }} · {{ r.error_reason || '无原因' }}</div>
            <div class="text-xs text-gray-400 mt-1">{{ r.created_at ? new Date(r.created_at).toLocaleString() : '--' }} · 重试次数: {{ r.retry_count || 0 }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[r.status] }">{{ r.status_label || r.status }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">死信详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">消息类型:</span> {{ selected.message_type }}</div>
          <div><span class="text-gray-500">来源:</span> {{ selected.source }}</div>
          <div><span class="text-gray-500">错误原因:</span> {{ selected.error_reason }}</div>
          <div><span class="text-gray-500">重试次数:</span> {{ selected.retry_count }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status }}</span></div>
          <div><span class="text-gray-500">创建时间:</span> {{ new Date(selected.created_at).toLocaleString() }}</div>
        </div>
        <div v-if="selected.original_payload" class="mb-4">
          <div class="text-sm font-medium text-gray-500 mb-1">原始消息</div>
          <pre class="bg-gray-50 p-3 rounded text-xs overflow-x-auto max-h-40">{{ typeof selected.original_payload === 'string' ? selected.original_payload : JSON.stringify(selected.original_payload, null, 2) }}</pre>
        </div>
        <div class="flex gap-2">
          <button v-if="selected.status !== 'resolved'" class="btn-primary text-sm" @click="retryMessage(selected.record_id)"><RotateCcw class="w-4 h-4 mr-1" />重试</button>
          <button v-if="selected.status !== 'resolved'" class="btn-secondary text-sm" @click="dismissMessage(selected.record_id)">忽略</button>
        </div>
      </div>
    </div>
  </div>
</template>
