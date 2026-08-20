import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { eventsApi } from '../api'
import type { EventHistoryItemDTO, PatientRiskSummaryDTO, RiskEventDTO } from '../types/api'

export const useWorkbenchStore = defineStore('workbench', () => {
  const patients = ref<PatientRiskSummaryDTO[]>([])
  const events = ref<RiskEventDTO[]>([])
  const selectedPatientId = ref<string | null>(null)
  const selectedEvent = ref<RiskEventDTO | null>(null)
  const eventHistory = ref<EventHistoryItemDTO[]>([])

  const loadingPatients = ref(false)
  const loadingEvents = ref(false)
  const loadingHistory = ref(false)
  const actionLoading = ref(false)
  const errorMessage = ref<string | null>(null)

  // Filters
  const severityFilter = ref<string>('all')
  const statusFilter = ref<string>('all')
  const searchQuery = ref<string>('')

  const filteredPatients = computed(() => {
    return patients.value.filter((p) => {
      if (severityFilter.value !== 'all' && p.highest_severity !== severityFilter.value) {
        return false
      }
      if (searchQuery.value) {
        const q = searchQuery.value.toLowerCase()
        const matchName = p.name.toLowerCase().includes(q)
        const matchBed = p.bed.toLowerCase().includes(q)
        const matchId = p.patient_id.toLowerCase().includes(q)
        if (!matchName && !matchBed && !matchId) return false
      }
      return true
    })
  })

  const filteredEvents = computed(() => {
    return events.value.filter((e) => {
      if (selectedPatientId.value && e.patient_id !== selectedPatientId.value) {
        return false
      }
      if (severityFilter.value !== 'all' && e.severity !== severityFilter.value) {
        return false
      }
      if (statusFilter.value !== 'all' && e.status !== statusFilter.value) {
        return false
      }
      return true
    })
  })

  const selectedPatient = computed(() => {
    if (!selectedPatientId.value) return null
    return patients.value.find((p) => p.patient_id === selectedPatientId.value) || null
  })

  async function fetchPatients() {
    loadingPatients.value = true
    errorMessage.value = null
    try {
      patients.value = await eventsApi.listPatients()
      if (patients.value.length > 0 && !selectedPatientId.value) {
        selectedPatientId.value = patients.value[0].patient_id
      }
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '获取患者风险列表失败'
    } finally {
      loadingPatients.value = false
    }
  }

  async function fetchEvents() {
    loadingEvents.value = true
    errorMessage.value = null
    try {
      events.value = await eventsApi.listEvents(selectedPatientId.value || undefined)
      if (events.value.length > 0 && !selectedEvent.value) {
        selectedEvent.value = events.value[0]
        await fetchHistory(events.value[0].event_id)
      }
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '获取风险事件列表失败'
    } finally {
      loadingEvents.value = false
    }
  }

  async function selectPatient(patientId: string) {
    selectedPatientId.value = patientId
    await fetchEvents()
  }

  async function selectEvent(event: RiskEventDTO) {
    selectedEvent.value = event
    await fetchHistory(event.event_id)
  }

  async function fetchHistory(eventId: string) {
    loadingHistory.value = true
    try {
      eventHistory.value = await eventsApi.getEventHistory(eventId)
    } catch {
      eventHistory.value = []
    } finally {
      loadingHistory.value = false
    }
  }

  async function acknowledgeEvent(eventId: string, note?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.acknowledge(eventId, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '签收失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function startAssessment(eventId: string, note?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.startAssessment(eventId, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '开始评估失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function recordAction(
    eventId: string,
    actionType: string,
    description: string,
    orders: string[] = [],
    note?: string
  ) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.recordAction(eventId, actionType, description, orders, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '记录处置失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function scheduleReview(eventId: string, minutes: number, note?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.scheduleReview(eventId, minutes, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '安排复核失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function resolveEvent(eventId: string, reason: string, note?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.resolve(eventId, reason, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '解除警报失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function dismissEvent(eventId: string, note?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.dismiss(eventId, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '标记假阳性失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function cancelEvent(eventId: string, note?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.cancel(eventId, note)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '取消数据错误失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function reopenEvent(eventId: string, reason: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.reopen(eventId, reason)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '重新打开失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  async function escalateEvent(eventId: string, toPriority: string, reason?: string) {
    actionLoading.value = true
    try {
      const updated = await eventsApi.escalate(eventId, toPriority, reason)
      _updateLocalEvent(updated)
      await fetchHistory(eventId)
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '升级优先级失败'
      return false
    } finally {
      actionLoading.value = false
    }
  }

  function _updateLocalEvent(updated: RiskEventDTO) {
    const idx = events.value.findIndex((e) => e.event_id === updated.event_id)
    if (idx !== -1) {
      events.value[idx] = updated
    }
    if (selectedEvent.value?.event_id === updated.event_id) {
      selectedEvent.value = updated
    }
  }

  return {
    patients,
    events,
    selectedPatientId,
    selectedPatient,
    selectedEvent,
    eventHistory,
    loadingPatients,
    loadingEvents,
    loadingHistory,
    actionLoading,
    errorMessage,
    severityFilter,
    statusFilter,
    searchQuery,
    filteredPatients,
    filteredEvents,
    fetchPatients,
    fetchEvents,
    selectPatient,
    selectEvent,
    fetchHistory,
    acknowledgeEvent,
    startAssessment,
    recordAction,
    scheduleReview,
    resolveEvent,
    dismissEvent,
    cancelEvent,
    reopenEvent,
    escalateEvent
  }
})
