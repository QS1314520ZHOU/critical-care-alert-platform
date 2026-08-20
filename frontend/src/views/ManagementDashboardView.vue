<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { BarChart3, RefreshCw, Download } from 'lucide-vue-next'
import { qualityDashboardApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const overview = ref<any>({})
const departments = ref<any[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const selectedDept = ref<any | null>(null)
const deptDetail = ref<any>({})

async function loadData() {
  loading.value = true
  error.value = null
  try {
    overview.value = await qualityDashboardApi.getOverview()
    departments.value = (await qualityDashboardApi.listDepartments()).departments || []
  } catch (e: any) {
    error.value = e?.detail || e?.error || e.message || '加载失败'
  } finally {
    loading.value = false
  }
}

async function viewDeptDetail(deptCode: string) {
  try {
    selectedDept.value = departments.value.find(d => d.dept_code === deptCode) || null
    deptDetail.value = await qualityDashboardApi.getDeptMetrics(deptCode)
  } catch { selectedDept.value = null }
}

async function exportReport(format = 'csv') {
  try {
    const result = await qualityDashboardApi.exportReport(format)
    alert('报告已导出: ' + (result.file_name || 'download'))
  } catch (e: any) { alert(e?.detail || '导出失败') }
}

onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><BarChart3 class="w-6 h-6" /> 管理驾驶舱</h1>
      <div class="flex gap-2">
        <button class="btn-secondary" @click="loadData"><RefreshCw class="w-4 h-4" /></button>
        <button class="btn-secondary" @click="exportReport('csv')"><Download class="w-4 h-4 mr-1" />导出报告</button>
      </div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" @retry="loadData" />
    <template v-else>
      <!-- Overview Cards -->
      <div class="grid grid-cols-4 gap-4">
        <div class="stat-card">
          <div class="stat-label">活跃风险事件</div>
          <div class="stat-value text-red-600">{{ overview.active_risk_events || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">平均响应时间(分钟)</div>
          <div class="stat-value text-amber-600">{{ overview.avg_response_minutes || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">SLA达标率</div>
          <div class="stat-value text-green-600">{{ overview.sla_compliance_rate || '0%' }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">误报率</div>
          <div class="stat-value text-gray-500">{{ overview.false_positive_rate || '0%' }}</div>
        </div>
      </div>

      <div class="grid grid-cols-4 gap-4">
        <div class="stat-card">
          <div class="stat-label">数据源健康率</div>
          <div class="stat-value text-blue-600">{{ overview.data_source_health_rate || '0%' }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">数据质量事件</div>
          <div class="stat-value text-orange-600">{{ overview.data_quality_issues || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">规则总数</div>
          <div class="stat-value">{{ overview.total_rules || 0 }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">活跃规则</div>
          <div class="stat-value text-green-600">{{ overview.active_rules || 0 }}</div>
        </div>
      </div>

      <!-- Department Quality Metrics -->
      <EmptyState v-if="departments.length === 0" title="暂无科室数据" description="尚未接入科室质量指标" />
      <div v-else class="space-y-4">
        <h2 class="text-lg font-semibold text-gray-800">科室质量指标</h2>
        <div class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="border-b border-gray-200">
                <th class="text-left p-3 font-medium text-gray-600">科室</th>
                <th class="text-left p-3 font-medium text-gray-600">活跃事件</th>
                <th class="text-left p-3 font-medium text-gray-600">平均响应</th>
                <th class="text-left p-3 font-medium text-gray-600">SLA达标率</th>
                <th class="text-left p-3 font-medium text-gray-600">数据质量</th>
                <th class="text-left p-3 font-medium text-gray-600">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in departments" :key="d.dept_code" class="border-b border-gray-100 hover:bg-gray-50 cursor-pointer" @click="viewDeptDetail(d.dept_code)">
                <td class="p-3 font-medium">{{ d.dept_name }}</td>
                <td class="p-3 text-red-600">{{ d.active_events || 0 }}</td>
                <td class="p-3 text-amber-600">{{ d.avg_response_minutes || 0 }}分钟</td>
                <td class="p-3">
                  <span class="px-2 py-0.5 rounded text-xs font-medium" :class="parseFloat(d.sla_compliance_rate) >= 90 ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'">
                    {{ d.sla_compliance_rate || '0%' }}
                  </span>
                </td>
                <td class="p-3">
                  <span class="px-2 py-0.5 rounded text-xs font-medium" :class="d.data_quality_issues > 0 ? 'bg-yellow-100 text-yellow-700' : 'bg-green-100 text-green-700'">
                    {{ d.data_quality_issues || 0 }} 条
                  </span>
                </td>
                <td class="p-3">
                  <button class="text-blue-600 text-xs hover:underline">详情</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <!-- Department Detail Modal -->
    <div v-if="selectedDept" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selectedDept = null">
      <div class="bg-white rounded-xl p-6 w-[650px] max-h-[80vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">{{ selectedDept.dept_name }} - 质量详情</h2>
          <button @click="selectedDept = null" class="text-gray-400 hover:text-gray-600">✕</button>
        </div>
        <div class="grid grid-cols-2 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">活跃事件:</span> <span class="text-red-600 font-bold">{{ deptDetail.active_events || 0 }}</span></div>
          <div><span class="text-gray-500">平均响应时间:</span> {{ deptDetail.avg_response_minutes || 0 }} 分钟</div>
          <div><span class="text-gray-500">SLA达标率:</span> {{ deptDetail.sla_compliance_rate || '0%' }}</div>
          <div><span class="text-gray-500">数据质量事件:</span> {{ deptDetail.data_quality_issues || 0 }}</div>
          <div><span class="text-gray-500">误报率:</span> {{ deptDetail.false_positive_rate || '0%' }}</div>
          <div><span class="text-gray-500">患者总数:</span> {{ deptDetail.total_patients || 0 }}</div>
        </div>
      </div>
    </div>
  </div>
</template>
