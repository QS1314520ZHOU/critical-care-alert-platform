<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { CreditCard, RefreshCw, Plus } from 'lucide-vue-next'
import { insuranceApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const claims = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const showCreateModal = ref(false)
const filterStatus = ref('')

const createForm = ref({
  patient_id: '',
  encounter_id: '',
  patient_name: '',
  insurance_type: '',
  insurance_number: '',
  diagnosis_code: '',
  total_amount: 0,
  insurance_amount: 0,
  self_pay_amount: 0,
  notes: ''
})

const statusColors: Record<string, string> = {
  draft: '#6b7280',
  submitted: '#3b82f6',
  reviewing: '#f59e0b',
  approved: '#22c55e',
  rejected: '#ef4444',
  paid: '#10b981'
}

async function loadData() {
  loading.value = true
  error.value = null
  try {
    const params: any = {}
    if (filterStatus.value) params.status = filterStatus.value
    const data = await insuranceApi.list(params)
    claims.value = data.claims || []
    stats.value = await insuranceApi.getStats()
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDetail(id: string) {
  try { selected.value = await insuranceApi.get(id) } catch { selected.value = null }
}

async function createClaim() {
  try {
    await insuranceApi.create(createForm.value)
    showCreateModal.value = false
    await loadData()
  } catch (e: any) { alert(e?.detail || '创建失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><CreditCard class="w-6 h-6" /> 医保与费用联动</h1>
      <div class="flex gap-2">
        <select v-model="filterStatus" class="input-field text-sm" @change="loadData">
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="submitted">已提交</option>
          <option value="reviewing">审核中</option>
          <option value="approved">已通过</option>
          <option value="rejected">已拒绝</option>
          <option value="paid">已结算</option>
        </select>
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-primary" @click="showCreateModal = true"><Plus class="w-4 h-4 mr-1" />新建医保单</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">医保单总数</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">审核中</div><div class="stat-value text-amber-600">{{ stats.reviewing_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已通过</div><div class="stat-value text-green-600">{{ stats.approved_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已结算</div><div class="stat-value text-blue-600">{{ stats.paid_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <EmptyState v-else-if="claims.length === 0" title="暂无医保记录" description="尚未创建医保费用记录" />

    <div v-else class="space-y-3">
      <div v-for="c in claims" :key="c.claim_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(c.claim_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ c.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ c.insurance_type }}</span></div>
            <div class="text-sm text-gray-500">总费用: ¥{{ c.total_amount }} · 自付: ¥{{ c.self_pay_amount }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[c.status] || '#6b7280' }">{{ c.status_label || c.status }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[600px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">医保单详情</h2>
          <button @click="selected = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">保险类型:</span> {{ selected.insurance_type }}</div>
          <div><span class="text-gray-500">保险号:</span> {{ selected.insurance_number }}</div>
          <div><span class="text-gray-500">诊断编码:</span> {{ selected.diagnosis_code }}</div>
          <div><span class="text-gray-500">总费用:</span> ¥{{ selected.total_amount }}</div>
          <div><span class="text-gray-500">保险支付:</span> ¥{{ selected.insurance_amount }}</div>
          <div><span class="text-gray-500">自付金额:</span> ¥{{ selected.self_pay_amount }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status }}</span></div>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">新建医保单</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <input v-model="createForm.insurance_type" placeholder="保险类型" class="input-field" />
          <input v-model="createForm.insurance_number" placeholder="保险号" class="input-field" />
          <input v-model="createForm.diagnosis_code" placeholder="诊断编码" class="input-field" />
          <div class="grid grid-cols-3 gap-3">
            <input v-model.number="createForm.total_amount" type="number" placeholder="总费用" class="input-field" />
            <input v-model.number="createForm.insurance_amount" type="number" placeholder="保险支付" class="input-field" />
            <input v-model.number="createForm.self_pay_amount" type="number" placeholder="自付金额" class="input-field" />
          </div>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createClaim" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
