<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Database, RefreshCw, Plus } from 'lucide-vue-next'
import { dataSourceApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const sources = ref<any[]>([])
const healthData = ref<any>({})
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterType = ref('')

const createForm = ref({
  name: '',
  type: 'hl7',
  connection_url: '',
  description: '',
  poll_interval_seconds: 60,
  enabled: true
})

const typeColors: Record<string, string> = {
  hl7: '#3b82f6',
  fhir: '#10b981',
  dicom: '#8b5cf6',
  csv: '#f59e0b',
  api: '#ec4899'
}

const statusColors: Record<string, string> = {
  healthy: '#22c55e',
  degraded: '#f59e0b',
  unhealthy: '#ef4444',
  unknown: '#6b7280'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterType.value) params.type = filterType.value
    const data = await dataSourceApi.list(params)
    sources.value = data.sources || []
    stats.value = await dataSourceApi.getStats()
    healthData.value = await dataSourceApi.listHealth()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await dataSourceApi.get(id) } catch { selected.value = null }
}

async function createSource() {
  try {
    await dataSourceApi.create(createForm.value)
    showCreateModal.value = false
    createForm.value = { name: '', type: 'hl7', connection_url: '', description: '', poll_interval_seconds: 60, enabled: true }
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Database class="w-6 h-6" /> 数据源管理</h1>
      <div class="flex gap-2">
        <select v-model="filterType" class="input-field text-sm" @change="loadData">
          <option value="">全部类型</option>
          <option value="hl7">HL7</option>
          <option value="fhir">FHIR</option>
          <option value="dicom">DICOM</option>
          <option value="csv">CSV</option>
          <option value="api">API</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />添加数据源</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">数据源总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">健康</div><div class="stat-value text-green-600">{{ stats.healthy_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">异常</div><div class="stat-value text-red-600">{{ stats.unhealthy_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">消息总量</div><div class="stat-value text-blue-600">{{ stats.total_messages || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="sources.length === 0" title="暂无数据源" description="尚未配置任何数据接入源" />

    <div v-else class="space-y-3">
      <div v-for="s in sources" :key="s.source_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(s.source_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ s.name }} <span class="px-2 py-0.5 rounded text-xs font-medium text-white ml-2" :style="{ backgroundColor: typeColors[s.type] || '#6b7280' }">{{ s.type }}</span></div>
            <div class="text-sm text-gray-500">{{ s.description || '无描述' }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="flex items-center gap-1 text-xs">
              <span class="w-2 h-2 rounded-full" :style="{ backgroundColor: statusColors[s.health_status] || '#6b7280' }"></span>
              {{ s.health_status_label || s.health_status || '未知' }}
            </span>
            <span class="text-xs text-gray-400">{{ s.last_message_at ? '最近消息: ' + new Date(s.last_message_at).toLocaleString() : '暂无消息' }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">数据源详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div><span class="text-gray-500">名称:</span> {{ selected.name }}</div>
          <div><span class="text-gray-500">类型:</span> {{ selected.type }}</div>
          <div><span class="text-gray-500">描述:</span> {{ selected.description || '无' }}</div>
          <div><span class="text-gray-500">健康状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.health_status] || '#6b7280' }">{{ selected.health_status }}</span></div>
          <div><span class="text-gray-500">轮询间隔:</span> {{ selected.poll_interval_seconds }}秒</div>
          <div><span class="text-gray-500">启用:</span> {{ selected.enabled ? '是' : '否' }}</div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">添加数据源</h2>
        <div class="space-y-3">
          <input v-model="createForm.name" placeholder="数据源名称" class="input-field" />
          <select v-model="createForm.type" class="input-field">
            <option value="hl7">HL7</option>
            <option value="fhir">FHIR</option>
            <option value="dicom">DICOM</option>
            <option value="csv">CSV</option>
            <option value="api">API</option>
          </select>
          <input v-model="createForm.connection_url" placeholder="连接地址" class="input-field" />
          <textarea v-model="createForm.description" placeholder="描述" class="input-field" rows="2"></textarea>
          <input v-model.number="createForm.poll_interval_seconds" type="number" placeholder="轮询间隔(秒)" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createSource" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
