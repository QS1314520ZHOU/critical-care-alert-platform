<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { GraduationCap, RefreshCw, Plus } from 'lucide-vue-next'
import { researchApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const topics = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterStatus = ref('')

const createForm = ref({
  title: '',
  topic: '',
  description: '',
  pi_name: '',
  department: '',
  status: 'planning',
  funding_source: '',
  expected_start_date: '',
  notes: ''
})

const statusColors: Record<string, string> = {
  planning: '#f59e0b',
  active: '#3b82f6',
  recruiting: '#8b5cf6',
  completed: '#22c55e',
  archived: '#6b7280'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await researchApi.list(params)
    topics.value = data.topics || []
    stats.value = await researchApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await researchApi.get(id) } catch { selected.value = null }
}

async function createTopic() {
  try {
    await researchApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><GraduationCap class="w-6 h-6" /> 科研课题管理</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="planning">规划中</option>
          <option value="active">进行中</option>
          <option value="recouting">招募中</option>
          <option value="completed">已完成</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建课题</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">课题总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">进行中</div><div class="stat-value text-blue-600">{{ stats.active_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">规划中</div><div class="stat-value text-amber-600">{{ stats.planning_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已完成</div><div class="stat-value text-green-600">{{ stats.completed_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="topics.length === 0" title="暂无科研课题" description="尚未创建科研课题" />

    <div v-else class="space-y-3">
      <div v-for="t in topics" :key="t.topic_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(t.topic_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ t.title }}</div>
            <div class="text-sm text-gray-500">{{ t.topic }} · PI: {{ t.pi_name }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[t.status] || '#6b7280' }">{{ t.status_label || t.status }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">课题详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div class="col-span-2"><span class="text-gray-500">标题:</span> {{ selected.title }}</div>
          <div><span class="text-gray-500">主题:</span> {{ selected.topic }}</div>
          <div><span class="text-gray-500">PI:</span> {{ selected.pi_name }}</div>
          <div><span class="text-gray-500">科室:</span> {{ selected.department }}</div>
          <div><span class="text-gray-500">资助来源:</span> {{ selected.funding_source || '无' }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status }}</span></div>
          <div><span class="text-gray-500">预计启动:</span> {{ selected.expected_start_date || '未设置' }}</div>
          <div class="col-span-2"><span class="text-gray-500">描述:</span> {{ selected.description || '无' }}</div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">新建科研课题</h2>
        <div class="space-y-3">
          <input v-model="createForm.title" placeholder="课题标题" class="input-field" />
          <input v-model="createForm.topic" placeholder="研究主题" class="input-field" />
          <textarea v-model="createForm.description" placeholder="描述" class="input-field" rows="3"></textarea>
          <input v-model="createForm.pi_name" placeholder="主要研究者" class="input-field" />
          <input v-model="createForm.department" placeholder="科室" class="input-field" />
          <input v-model="createForm.funding_source" placeholder="资助来源" class="input-field" />
          <input v-model="createForm.expected_start_date" type="date" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createTopic" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
