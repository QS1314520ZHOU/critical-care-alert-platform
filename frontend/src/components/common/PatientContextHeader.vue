<script setup lang="ts">
import type { PatientRiskSummaryDTO } from '../../types/api'
import RiskBadge from './RiskBadge.vue'

defineProps<{
  patient?: PatientRiskSummaryDTO | null
  patientId?: string
  bed?: string
  ward?: string
  name?: string
}>()
</script>

<template>
  <div class="patient-context-header">
    <div class="header-left">
      <div class="bed-pill">
        {{ patient?.bed || bed || '未分床' }}
      </div>
      <div class="patient-info">
        <div class="name-row">
          <span class="patient-name">{{ patient?.name || name || '未知患者' }}</span>
          <span class="patient-id">ID: {{ patient?.patient_id || patientId || '--' }}</span>
          <span class="ward-tag">{{ patient?.ward || ward || '重症监护病区' }}</span>
        </div>
      </div>
    </div>

    <div
      v-if="patient"
      class="header-right"
    >
      <div class="severity-group">
        <span class="label">最高严重级别:</span>
        <RiskBadge
          :severity="patient.highest_severity"
          :pulse="true"
        />
        <RiskBadge :priority="patient.highest_priority" />
      </div>
      <div class="event-count">
        活跃事件: <strong>{{ patient.active_events_count }}</strong>
      </div>
    </div>
  </div>
</template>

<style scoped>
.patient-context-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.875rem 1.25rem;
  background-color: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
  margin-bottom: 1rem;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.bed-pill {
  background-color: var(--primary-600);
  color: #ffffff;
  font-weight: 700;
  font-size: 1rem;
  padding: 0.35rem 0.85rem;
  border-radius: var(--radius-sm);
  font-family: var(--font-mono);
}

.name-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.patient-name {
  font-weight: 700;
  font-size: 1.125rem;
  color: var(--text-primary);
}

.patient-id {
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  color: var(--text-muted);
}

.ward-tag {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  padding: 0.15rem 0.5rem;
  border-radius: var(--radius-sm);
  font-size: 0.75rem;
  color: var(--text-secondary);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 1.5rem;
}

.severity-group {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.severity-group .label {
  font-size: 0.8125rem;
  color: var(--text-muted);
}

.event-count {
  font-size: 0.8125rem;
  color: var(--text-secondary);
}

.event-count strong {
  color: var(--color-critical);
  font-weight: 700;
}
</style>
