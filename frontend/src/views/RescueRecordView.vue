<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Siren, RefreshCw, XCircle, Plus, Users, Activity } from 'lucide-vue-next'
import { rescueRecordApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const records = ref<any[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const timeline = ref<any[]>([])
const team = ref<any[]>([])
const showCreateModal = ref(false)
const showTimelineModal = ref(false)
const timelineForm = ref({ event_type: 'action', title: '', description: '', heart_rate: null as number | null, spo2: null as number | null, drug_name: '', drug_dose: '', drug_route: '' })
const createForm = ref({ patient_id: '', encounter_id: '', patient_name: '', rescue_type: 'cardiac_arrest', trigger_reason: '', team_leader_name: '' })

const statusColors: Record<string, string> = { in_progress: '#ef4444', rosc: '#22c55e', terminated: '#6b7280', transferred: '#3b82f6' }

async function loadData() {
  loading.value = true; error.value = null
  try { records.value = (await rescueRecordApi.listActive()).records } catch (e: any) { error.value = e.message } finally { loading.value = false }
}
async function viewDetail(id: string) { selected.value = await rescueRecordApi.get(id); timeline.value = (await rescueRecordApi.getTimeline(id)).entries; team.value = (await rescueRecordApi.getTeam(id)).members }
async function addTimelineEntry() {
  if (!selected.value) return
  await rescueRecordApi.addTimeline(selected.value.rescue_id, timelineForm.value)
  timeline.value = (await rescueRecordApi.getTimeline(selected.value.rescue_id)).entries
  showTimelineModal.value = false
  timelineForm.value = { event_type: 'action', title: '', description: '', heart_rate: null, spo2: null, drug_name: '', drug_dose: '', drug_route: '' }
}
async function endRescue(outcome: string) {
  if (!selected.value) return
  selected.value = await rescueRecordApi.end(selected.value.rescue_id, { outcome, expected_version: selected.value.version, outcome_notes: outcome === 'rosc' ? '自主循环恢复' : '终止抢救' })
  await loadData()
}
async function startRescue() { await rescueRecordApi.start(createForm.value); showCreateModal.value = false; await loadData() }
onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Siren class="w-6 h-6 text-red-600" /> 抢救记录</h1>
      <div class="flex gap-2">
        <button @click="loadData" class="btn-secondary"><RefreshCw class="w-4 h-4" /></button>
        <button @click="showCreateModal = true" class="btn-danger"><Plus class="w-4 h-4" /> 开始抢救</button>
      </div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" @retry="loadData" />
    <EmptyState v-else-if="records.length === 0" message="暂无进行中的抢救" />

    <div v-else class="space-y-3">
      <div v-for="r in records" :key="r.rescue_id" class="card cursor-pointer hover:shadow-md transition border-l-4 border-red-500" @click="viewDetail(r.rescue_id)">
        <div class="flex items-center justify-between">
          <div>
            <div class="font-semibold text-red-700">{{ r.patient_name || '未知患者' }} <span class="text-sm text-gray-500">{{ r.bed_code }}</span></div>
            <div class="text-sm text-gray-500">{{ r.trigger_reason || r.rescue_type }}</div>
          </div>
          <span class="px-2 py-1 rounded text-xs font-medium text-white" :style="{ backgroundColor: statusColors[r.status] }">{{ r.status_label }}</span>
        </div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[800px] max-h-[85vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold text-red-700">抢救记录</h2>
          <button @click="selected = null"><XCircle class="w-5 h-5" /></button>
        </div>
        <div class="grid grid-cols-3 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">患者:</span> {{ selected.patient_name }}</div>
          <div><span class="text-gray-500">床位:</span> {{ selected.bed_code }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label }}</span></div>
          <div><span class="text-gray-500">触发:</span> {{ selected.trigger_reason }}</div>
          <div><span class="text-gray-500">时长:</span> {{ Math.floor(selected.duration_seconds / 60) }}分钟</div>
          <div><span class="text-gray-500">除颤:</span> {{ selected.defibrillation_count }}次</div>
        </div>

        <div v-if="selected.status === 'in_progress'" class="flex gap-2 mb-4">
          <button @click="showTimelineModal = true" class="btn-primary"><Plus class="w-4 h-4" /> 记录事件</button>
          <button @click="endRescue('rosc')" class="btn-success">ROSC</button>
          <button @click="endRescue('terminated')" class="btn-danger">终止抢救</button>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div>
            <h3 class="font-semibold mb-2 flex items-center gap-1"><Activity class="w-4 h-4" /> 时间轴</h3>
            <div class="space-y-2 max-h-60 overflow-y-auto">
              <div v-for="e in timeline" :key="e.entry_id" class="flex gap-2 text-sm border-l-2 pl-2" :class="e.event_type === 'vital_sign' ? 'border-blue-400' : e.event_type === 'drug' ? 'border-green-400' : 'border-gray-300'">
                <div class="text-gray-400 w-20 shrink-0 text-xs">{{ new Date(e.timestamp).toLocaleTimeString() }}</div>
                <div><span class="font-medium">{{ e.title }}</span><span v-if="e.description" class="text-gray-500"> — {{ e.description }}</span></div>
              </div>
            </div>
          </div>
          <div>
            <h3 class="font-semibold mb-2 flex items-center gap-1"><Users class="w-4 h-4" /> 团队</h3>
            <div class="space-y-1">
              <div v-for="m in team" :key="m.member_id" class="text-sm">
                <span class="font-medium">{{ m.actor_name }}</span> <span class="text-gray-500">{{ m.role }}</span>
              </div>
              <div v-if="team.length === 0" class="text-sm text-gray-400">暂无团队成员</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="showTimelineModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showTimelineModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">记录事件</h2>
        <div class="space-y-3">
          <select v-model="timelineForm.event_type" class="input-field"><option value="action">操作</option><option value="vital_sign">生命体征</option><option value="drug">用药</option><option value="assessment">评估</option><option value="decision">决策</option></select>
          <input v-model="timelineForm.title" placeholder="标题" class="input-field" />
          <input v-model="timelineForm.description" placeholder="描述" class="input-field" />
          <div v-if="timelineForm.event_type === 'vital_sign'" class="grid grid-cols-2 gap-2">
            <div><label class="text-xs text-gray-500">心率</label><input v-model.number="timelineForm.heart_rate" type="number" class="input-field" /></div>
            <div><label class="text-xs text-gray-500">SpO2</label><input v-model.number="timelineForm.spo2" type="number" class="input-field" /></div>
          </div>
          <div v-if="timelineForm.event_type === 'drug'" class="grid grid-cols-3 gap-2">
            <input v-model="timelineForm.drug_name" placeholder="药品名" class="input-field" />
            <input v-model="timelineForm.drug_dose" placeholder="剂量" class="input-field" />
            <input v-model="timelineForm.drug_route" placeholder="途径" class="input-field" />
          </div>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showTimelineModal = false" class="btn-secondary">取消</button>
          <button @click="addTimelineEntry" class="btn-primary">记录</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold text-red-700 mb-4">开始抢救</h2>
        <div class="space-y-3">
          <input v-model="createForm.patient_id" placeholder="患者ID" class="input-field" />
          <input v-model="createForm.encounter_id" placeholder="就诊ID" class="input-field" />
          <input v-model="createForm.patient_name" placeholder="患者姓名" class="input-field" />
          <select v-model="createForm.rescue_type" class="input-field"><option value="cardiac_arrest">心跳骤停</option><option value="respiratory_failure">呼吸衰竭</option><option value="shock">休克</option></select>
          <textarea v-model="createForm.trigger_reason" placeholder="触发原因" class="input-field" rows="2"></textarea>
          <input v-model="createForm.team_leader_name" placeholder="抢救组长" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="startRescue" class="btn-danger">开始抢救</button>
        </div>
      </div>
    </div>
  </div>
</template>
