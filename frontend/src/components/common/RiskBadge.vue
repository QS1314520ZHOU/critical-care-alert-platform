<script setup lang="ts">
import { computed } from 'vue'
import type { AlertSeverity, Priority, RiskLevel } from '../../types/api'

const props = defineProps<{
  severity?: AlertSeverity
  priority?: Priority
  riskLevel?: RiskLevel
  status?: string
  pulse?: boolean
}>()

const badgeClass = computed(() => {
  if (props.severity) {
    return `badge-${props.severity}`
  }
  if (props.riskLevel) {
    return `badge-${props.riskLevel}`
  }
  if (props.priority) {
    switch (props.priority) {
      case 'P0': return 'badge-critical'
      case 'P1': return 'badge-high'
      case 'P2': return 'badge-warning'
      case 'P3': return 'badge-info'
    }
  }
  if (props.status) {
    switch (props.status) {
      case 'open': return 'badge-critical'
      case 'acknowledged': return 'badge-high'
      case 'assessing': return 'badge-warning'
      case 'action_in_progress': return 'badge-info'
      case 'pending_review': return 'badge-warning'
      case 'resolved': return 'badge-success'
      default: return 'badge-unknown'
    }
  }
  return 'badge-unknown'
})

const label = computed(() => {
  if (props.severity) {
    const map: Record<AlertSeverity, string> = {
      critical: '极危重',
      high: '高危',
      warning: '中危',
      info: '关注',
      ungraded: '未定级'
    }
    return map[props.severity] || props.severity
  }
  if (props.riskLevel) {
    const map: Record<RiskLevel, string> = {
      high: '高风险',
      medium: '中风险',
      low: '低风险',
      unknown: '未知风险'
    }
    return map[props.riskLevel] || props.riskLevel
  }
  if (props.priority) {
    return props.priority
  }
  if (props.status) {
    const map: Record<string, string> = {
      open: '待签收',
      acknowledged: '已签收',
      assessing: '评估中',
      action_in_progress: '处置中',
      pending_review: '待复核',
      resolved: '已解除',
      dismissed_false_positive: '误报关闭',
      cancelled_data_error: '数据错误取消'
    }
    return map[props.status] || props.status
  }
  return ''
})
</script>

<template>
  <span
    class="risk-badge"
    :class="[badgeClass, { 'pulse-critical': pulse && (severity === 'critical' || priority === 'P0') }]"
  >
    <span class="badge-dot" />
    <slot>{{ label }}</slot>
  </span>
</template>

<style scoped>
.risk-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  padding: 0.2rem 0.6rem;
  border-radius: var(--radius-full);
  font-size: 0.75rem;
  font-weight: 600;
  border: 1px solid transparent;
  line-height: 1.2;
}

.badge-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: currentColor;
}

.badge-critical {
  background-color: var(--color-critical-bg);
  border-color: var(--color-critical-border);
  color: var(--color-critical-text);
}

.badge-high {
  background-color: var(--color-high-bg);
  border-color: var(--color-high-border);
  color: var(--color-high-text);
}

.badge-warning {
  background-color: var(--color-warning-bg);
  border-color: var(--color-warning-border);
  color: var(--color-warning-text);
}

.badge-info {
  background-color: var(--color-info-bg);
  border-color: var(--color-info-border);
  color: var(--color-info-text);
}

.badge-success {
  background-color: var(--color-success-bg);
  border-color: var(--color-success-border);
  color: var(--color-success-text);
}

.badge-unknown {
  background-color: var(--color-unknown-bg);
  border-color: var(--color-unknown-border);
  color: var(--color-unknown-text);
}
</style>
