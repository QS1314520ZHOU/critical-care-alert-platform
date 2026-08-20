<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { BookOpen, RefreshCw, Plus } from 'lucide-vue-next'
import { evidenceApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const records = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterTopic = ref('')

const createForm = ref({
  patient_id: '',
  topic: '',
  title: '',
  source_type: 'clinical_guideline',
  evidence_level: 'moderate',
  summary: '',
  references: '',
  relevance_score: 0
})

const levelColors: Record<string, string> = {
  high: '#22c55e',
  moderate: '#f59e0b',
  low: '#3b82f6',
  very_low: '#6b7280'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterTopic.value) params.topic = filterTopic.value
    const data = await evidenceApi.list(params)
    records.value = data.records || []
    stats.value = await evidenceApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await evidenceApi.get(id) } catch { selected.value = null }
}

async function createRecord() {
  try {
    await evidenceApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><BookOpen class="w-6 h-6" /> 循证与科研支持</h1>
      <div class="flex gap-2">
        <input v-model="filterTopic" placeholder="主题筛选" class="input-field text-sm w-40" @change="loadData" />
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />添加证据</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">证据总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">高级别</div><div class="stat-value text-green-600">{{ stats.high_level_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">中级别</div><div class="stat-value text-amber-600">{{ stats.moderate_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">低级别</div><div class="stat-value text-gray-500">{{ stats.low_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="records.length === 0" title="暂无循证记录" description="尚未录入循证医学证据" />

    <div v-else class="space-y-3">
      <div v-for="r in records" :key="r.record_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(r.record_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ r.title || '未命名' }}</div>
            <div class="text-sm text-gray-500">{{ r.topic }} · {{ r.source_type_label || r.source_type }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: levelColors[r.evidence_level] || '#6b7280' }">{{ r.evidence_level }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">证据详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div class="col-span-2"><span class="text-gray-500">标题:</span> {{ selected.title }}</div>
          <div><span class="text-gray-500">主题:</span> {{ selected.topic }}</div>
          <div><span class="text-gray-500">来源类型:</span> {{ selected.source_type }}</div>
          <div><span class="text-gray-500">证据级别:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: levelColors[selected.evidence_level] }">{{ selected.evidence_level }}</span></div>
          <div><span class="text-gray-500">相关度:</span> {{ selected.relevance_score }}</div>
          <div class="col-span-2"><span class="text-gray-500">摘要:</span> {{ selected.summary }}</div>
          <div class="col-span-2"><span class="text-gray-500">参考文献:</span> {{ selected.references || '无' }}</div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[550px]">
        <h2 class="text-xl font-bold mb-4">添加循证记录</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="关联患者ID (可选)" class="input-field" />
          <input v-model="createForm.topic" placeholder="主题" class="input-field" />
          <input v-model="createForm.title" placeholder="标题" class="input-field" />
          <select v-model="createForm.source_type" class="input-field">
            <option value="clinical_guideline">临床指南</option>
            <option value="systematic_review">系统综述</option>
            <option value="rct">随机对照试验</option>
            <option value="observational">观察性研究</option>
            <option value="case_report">病例报告</option>
          </select>
          <select v-model="createForm.evidence_level" class="input-field">
            <option value="high">高级别</option>
            <option value="moderate">中级别</option>
            <option value="low">低级别</option>
            <option value="very_low">极低</option>
          </select>
          <textarea v-model="createForm.summary" placeholder="摘要" class="input-field" rows="4"></textarea>
          <textarea v-model="createForm.references" placeholder="参考文献" class="input-field" rows="2"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createRecord" class="btn-primary">添加</button>
        </div>
      </div>
    </div>
  </div>
</template>
