<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Bed, RefreshCw, Plus } from 'lucide-vue-next'
import { icuBedApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const pools = ref<any[]>([])
const beds = ref<any[]>([])
const selectedIcu = ref('')
const loading = ref(true)
const error = ref<string | null>(null)
const showCreateModal = ref(false)
const createForm = ref({ bed_code: '', bed_name: '', icu_code: '', icu_name: '', bed_type: 'standard' })

const statusColors: Record<string, string> = { available: '#22c55e', occupied: '#ef4444', reserved: '#f59e0b', maintenance: '#8b5cf6', cleaning: '#3b82f6' }

async function loadData() {
  loading.value = true; error.value = null
  try { pools.value = (await icuBedApi.getPools()).pools; if (pools.value.length > 0) { selectedIcu.value = pools.value[0].icu_code; await loadBeds() } } catch (e: any) { error.value = e.message } finally { loading.value = false }
}
async function loadBeds() { beds.value = (await icuBedApi.list(selectedIcu.value)).beds }
async function createBed() { await icuBedApi.create(createForm.value); showCreateModal.value = false; await loadData() }
async function transitionBed(bedId: string, target: string, version: number) { await icuBedApi.transition(bedId, { target_status: target, expected_version: version }); await loadBeds() }
onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><Bed class="w-6 h-6" /> ICU 床位池</h1>
      <div class="flex gap-2">
        <button @click="loadData" class="btn-secondary"><RefreshCw class="w-4 h-4" /></button>
        <button @click="showCreateModal = true" class="btn-primary"><Plus class="w-4 h-4" /> 添加床位</button>
      </div>
    </div>

    <div class="flex gap-3">
      <div v-for="p in pools" :key="p.icu_code" class="card cursor-pointer" :class="{ 'ring-2 ring-blue-500': selectedIcu === p.icu_code }" @click="selectedIcu = p.icu_code; loadBeds()">
        <div class="text-sm text-gray-500">{{ p.icu_name }}</div>
        <div class="text-lg font-bold">{{ p.available_beds }}/{{ p.total_beds }} 可用</div>
        <div class="w-full bg-gray-200 rounded-full h-2 mt-1"><div class="bg-green-500 h-2 rounded-full" :style="{ width: (p.occupancy_rate * 100) + '%' }"></div></div>
      </div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" @retry="loadData" />
    <EmptyState v-else-if="beds.length === 0" message="暂无床位" />

    <div v-else class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
      <div v-for="b in beds" :key="b.bed_id" class="card">
        <div class="flex items-center justify-between mb-2">
          <div class="font-semibold">{{ b.bed_code }}</div>
          <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[b.status] }">{{ b.status_label }}</span>
        </div>
        <div class="text-sm text-gray-500">{{ b.bed_name }}</div>
        <div v-if="b.patient_name" class="text-sm mt-1">患者: {{ b.patient_name }}</div>
        <div class="flex gap-1 mt-2">
          <button v-if="b.status === 'available'" @click="transitionBed(b.bed_id, 'maintenance', b.version)" class="text-xs px-2 py-1 bg-purple-100 text-purple-700 rounded">维护</button>
          <button v-if="b.status === 'maintenance'" @click="transitionBed(b.bed_id, 'available', b.version)" class="text-xs px-2 py-1 bg-green-100 text-green-700 rounded">就绪</button>
          <button v-if="b.status === 'cleaning'" @click="transitionBed(b.bed_id, 'available', b.version)" class="text-xs px-2 py-1 bg-green-100 text-green-700 rounded">就绪</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">添加床位</h2>
        <div class="space-y-3">
          <input v-model="createForm.bed_code" placeholder="床位编号 (如 MICU-01)" class="input-field" />
          <input v-model="createForm.bed_name" placeholder="床位名称" class="input-field" />
          <input v-model="createForm.icu_code" placeholder="ICU代码 (如 MICU)" class="input-field" />
          <input v-model="createForm.icu_name" placeholder="ICU名称" class="input-field" />
          <select v-model="createForm.bed_type" class="input-field"><option value="standard">标准</option><option value="isolation">隔离</option><option value="negative_pressure">负压</option></select>
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createBed" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
