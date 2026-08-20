import { defineStore } from 'pinia'
import { ref } from 'vue'
import { monitoringApi } from '../api'
import type { MonitoringDashboardResponseDTO, MonitoringPatientCard, MonitoringSummaryDTO } from '../types/api'

export const useMonitoringStore = defineStore('monitoring', () => {
  const summary = ref<MonitoringSummaryDTO | null>(null)
  const patientCards = ref<MonitoringPatientCard[]>([])
  const loading = ref(false)
  const autoRefresh = ref(true)
  const refreshIntervalSeconds = ref(15)
  const errorMessage = ref<string | null>(null)

  async function loadData(facilityId?: string) {
    loading.value = true
    errorMessage.value = null
    try {
      const res: MonitoringDashboardResponseDTO = await monitoringApi.getDashboard({ facility_id: facilityId })
      summary.value = res.summary
      patientCards.value = res.patient_cards
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '获取大屏监控数据失败'
    } finally {
      loading.value = false
    }
  }

  return {
    summary,
    patientCards,
    loading,
    autoRefresh,
    refreshIntervalSeconds,
    errorMessage,
    loadData
  }
})
