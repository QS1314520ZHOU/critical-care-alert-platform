<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ArrowRightLeft, RefreshCw, Plus, Trash2 } from 'lucide-vue-next'
import { mappingApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const mappings = ref<any[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterSource = ref('')

const createForm = ref({
  source_system: '',
  target_system: '',
  source_code: '',
  target_code: '',
  source_name: '',
  target_name: '',
  mapping_type: 'exact',
  notes: ''
})

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterSource.value) params.source_system = filterSource.value
    const data = await mappingApi.list(params)
    mappings.value = data.mappings || []
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await mappingApi.get(id) } catch { selected.value = null }
}

async function createMapping() {
  try {
    await mappingApi.create(createForm.value)
    showCreateModal.value = false
    createForm.value = { source_system: '', target_system: '', source_code: '', target_code: '', source_name: '', target_name: '', mapping_type: 'exact', notes: '' }
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

async function deleteMapping(id: string) {
  if (!confirm('确认删除该映射规则？')) return
  try {
    await mappingApi.delete(id)
    selected.value = null
    await loadData()
  } catch (e: any) { alert(e?.detail || '删除失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><ArrowRightLeft class="w-6 h-6" /> 编码映射</h1>
      <div class="flex gap-2">
        <input v-model="filterSource" placeholder="源系统筛选" class="input-field text-sm w-40" @change="loadData" />
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />添加映射</button>
      </div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="mappings.length === 0" title="暂无映射规则" description="尚未创建编码映射规则" />

    <div v-else class="space-y-3">
      <div v-for="m in mappings" :key="m.mapping_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(m.mapping_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ m.source_system }} → {{ m.target_system }}</div>
            <div class="text-sm text-gray-500">{{ m.source_code }} ({{ m.source_name }}) → {{ m.target_code }} ({{ m.target_name }})</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium bg-gray-100 text-gray-700">{{ m.mapping_type }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[550px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">映射详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div><span class="text-gray-500">源系统:</span> {{ selected.source_system }}</div>
          <div><span class="text-gray-500">目标系统:</span> {{ selected.target_system }}</div>
          <div><span class="text-gray-500">源编码:</span> {{ selected.source_code }}</div>
          <div><span class="text-gray-500">目标编码:</span> {{ selected.target_code }}</div>
          <div><span class="text-gray-500">源名称:</span> {{ selected.source_name }}</div>
          <div><span class="text-gray-500">目标名称:</span> {{ selected.target_name }}</div>
          <div><span class="text-gray-500">类型:</span> {{ selected.mapping_type }}</div>
          <div><span class="text-gray-500">备注:</span> {{ selected.notes || '无' }}</div>
        </div>
        <div class="flex gap-2 mt-4">
          <button class="btn-danger text-sm" @click="deleteMapping(selected.mapping_id)"><Trash2 class="w-4 h-4 mr-1" />删除</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">添加映射规则</h2>
        <div class="space-y-3">
          <input v-model="createForm.source_system" placeholder="源系统" class="input-field" />
          <input v-model="createForm.target_system" placeholder="目标系统" class="input-field" />
          <input v-model="createForm.source_code" placeholder="源编码" class="input-field" />
          <input v-model="createForm.target_code" placeholder="目标编码" class="input-field" />
          <input v-model="createForm.source_name" placeholder="源名称" class="input-field" />
          <input v-model="createForm.target_name" placeholder="目标名称" class="input-field" />
          <select v-model="createForm.mapping_type" class="input-field">
            <option value="exact">精确映射</option>
            <option value="approximate">近似映射</option>
            <option value="one_to_many">一对多</option>
          </select>
          <textarea v-model="createForm.notes" placeholder="备注" class="input-field" rows="2"></textarea>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createMapping" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
