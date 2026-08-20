<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ClipboardCheck, RefreshCw, XCircle } from 'lucide-vue-next'
import { transferAssessmentApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const assessments = ref<any[]>([])
const stats = ref<any>({})
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const timeline = ref<any[]>([])
const showCreateModal = ref(false)
const createForm = ref({ patient_id: '', encounter_id: '', patient_name: '', transfer_type: 'intra_hospital', source_location: '', destination_location: '', transfer_reason: '', vital_signs_score: 8, respiratory_score: 8, circulatory_score: 8, neurological_score: 8, medication_score: 8, equipment_score: 8 })

const statusColors: Record<string, string> = { draft: '#6b7280', submitted: '#f59e0b', reviewed: '#3b82f6', approved: '#22c55e', rejected: '#ef4444', cancelled: '#6b7280' }
const riskColors: Record<string, string> = { low: '#22c55e', moderate: '#f59e0b', high: '#f97316', critical: '#ef4444' }

async function loadData() {
  loading.value = true; error.value = null
  try { assessments.value = (await transferAssessmentApi.list()).assessments; stats.value = await transferAssessmentApi.getStats() } catch (e: any) { error.value = e.message } finally { loading.value = false }
}
async function viewDetail(id: string) { selected.value = await transferAssessmentApi.get(id); timeline.value = (await transferAssessmentApi.getTimeline(id)).entries }
async function transitionStatus(target: string, note = '') {
  if (!selected.value) return
  selected.value = await transferAssessmentApi.transition(selected.value.assessment_id, { target_status: target, expected_version: selected.value.version, note })
  timeline.value = (await transferAssessmentApi.getTimeline(selected.value.assessment_id)).entries
  await loadData()
}
async function createAssessment() { await transferAssessmentApi.create(createForm.value); showCreateModal.value = false; await loadData() }
onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><ClipboardCheck class="w-6 h-6" /> 转运评估</h1>
      <div class="flex gap-2">
        <button @click="loadData" class="btn-secondary"><RefreshCw class="w-4 h-4" /></button>
        <button @click="showCreateModal = true" class="btn-primary">新建评估</button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-4">
      <div class="stat-card"><div class="stat-label">待审核</div><div class="stat-value text-amber-600">{{ stats.submitted_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已批准</div><div class="stat-value text-green-600">{{ stats.approved_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">已拒绝</div><div class="stat-value text-red-600">{{ stats.rejected_count || 0 }}</div></div>
      <div class="stat-card"><div class="stat-label">总计</div><div class="stat-value">{{ stats.total_count || 0 }}</div></div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" @retry="loadData" />
    <EmptyState v-else-if="assessments.length === 0" message="暂无评估" />

    <div v-else class="space-y-3">
      <div v-for="a in assessments" :key="a.assessment_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(a.assessment_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold">{{ a.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ a.source_location }} → {{ a.destination_location }}</span></div>
            <div class="text-sm text-gray-500">{{ a.transfer_reason || '无原因' }}</div>
          </div>
          <div class="flex items-center gap-2">
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[a.status] }">{{ a.status_label }}</span>
            <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: riskColors[a.risk_level] }">{{ a.risk_level_label }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[700px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">评估详情</h2>
          <button @click="selected = null"><XCircle class="w-5 h-5" /></button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">转运类型:</span> {{ selected.transfer_type }}</div>
          <div><span class="text-gray-500">路线:</span> {{ selected.source_location }} → {{ selected.destination_location }}</div>
          <div><span class="text-gray-500">总分:</span> <span class="font-bold" :style="{ color: riskColors[selected.risk_level] }">{{ selected.total_score }}</span></div>
          <div><span class="text-gray-500">风险等级:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: riskColors[selected.risk_level] }">{{ selected.risk_level_label }}</span></div>
          <div><span class="text-gray-500">适合转运:</span> {{ selected.is_transferable ? '是' : '否' }}</div>
        </div>
        <div class="flex gap-2 mb-4">
          <button v-if="selected.status === 'draft'" @click="transitionStatus('submitted', '提交审核')" class="btn-primary">提交审核</button>
          <button v-if="selected.status === 'submitted'" @click="transitionStatus('approved', '批准转运')" class="btn-primary">批准</button>
          <button v-if="selected.status === 'submitted'" @click="transitionStatus('rejected', '拒绝')" class="btn-danger">拒绝</button>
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
        <h2 class="text-xl font-bold mb-4">新建转运评估</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <select v-model="createForm.transfer_type" class="input-field"><option value="intra_hospital">院内转运</option><option value="icu_to_icu">ICU间转运</option><option value="or_to_icu">手术室到ICU</option></select>
          <input v-model="createForm.source_location" placeholder="转出地点" class="input-field" />
          <input v-model="createForm.destination_location" placeholder="目的地" class="input-field" />
          <textarea v-model="createForm.transfer_reason" placeholder="转运原因" class="input-field" rows="2"></textarea>
          <div class="grid grid-cols-3 gap-2">
            <div><label class="text-xs text-gray-500">生命体征</label><input v-model.number="createForm.vital_signs_score" type="number" min="0" max="10" class="input-field" /></div>
            <div><label class="text-xs text-gray-500">呼吸</label><input v-model.number="createForm.respiratory_score" type="number" min="0" max="10" class="input-field" /></div>
            <div><label class="text-xs text-gray-500">循环</label><input v-model.number="createForm.circulatory_score" type="number" min="0" max="10" class="input-field" /></div>
          </div>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createAssessment" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
