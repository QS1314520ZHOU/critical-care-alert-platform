<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { FileText, RefreshCw, Eye } from 'lucide-vue-next'
import { auditApi } from '../api'
import type { AuditEventDTO } from '../types/api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const events = ref<AuditEventDTO[]>([])
const total = ref(0)
const loading = ref(false)
const errorMessage = ref<string | null>(null)

// Filters
const filterActor = ref('')
const filterResource = ref('')
const filterAction = ref('')

// Detail Modal
const selectedEvent = ref<AuditEventDTO | null>(null)

onMounted(async () => {
  await loadAuditEvents()
})

async function loadAuditEvents() {
  loading.value = true
  errorMessage.value = null
  try {
    const res = await auditApi.listEvents({
      actor_id: filterActor.value || undefined,
      resource: filterResource.value || undefined,
      action: filterAction.value || undefined,
      limit: 50
    })
    events.value = res.items
    total.value = res.total
  } catch (err: any) {
    errorMessage.value = err.detail || err.error || '获取审计日志失败'
  } finally {
    loading.value = false
  }
}

function viewDetail(event: AuditEventDTO) {
  selectedEvent.value = event
}
</script>

<template>
  <div class="audit-view card">
    <div class="card-header">
      <div class="header-title">
        <FileText class="header-icon text-primary" />
        <h3>全院临床与数据操作审计日志 (追加不可篡改)</h3>
        <span class="count-badge">总计: {{ total }} 条记录</span>
      </div>

      <div class="header-filters">
        <input
          v-model="filterActor"
          type="text"
          class="form-input filter-input"
          placeholder="按操作者 ID 筛选..."
          @keyup.enter="loadAuditEvents"
        >
        <select
          v-model="filterResource"
          class="form-select filter-select"
          @change="loadAuditEvents"
        >
          <option value="">
            所有资源类型
          </option>
          <option value="risk_event">
            风险事件 (risk_event)
          </option>
          <option value="clinical_task">
            临床任务 (clinical_task)
          </option>
          <option value="notification">
            通知 (notification)
          </option>
          <option value="patient_record">
            患者记录 (patient_record)
          </option>
          <option value="role">
            角色与权限 (role)
          </option>
          <option value="system">
            系统运维 (system)
          </option>
        </select>
        <select
          v-model="filterAction"
          class="form-select filter-select"
          @change="loadAuditEvents"
        >
          <option value="">
            所有操作动作
          </option>
          <option value="create">
            创建 (create)
          </option>
          <option value="update">
            更新 (update)
          </option>
          <option value="state_transition">
            状态流转 (state_transition)
          </option>
          <option value="delete">
            删除 (delete)
          </option>
          <option value="read">
            查阅导出 (read)
          </option>
        </select>
        <button
          class="btn btn-secondary btn-sm"
          @click="loadAuditEvents"
        >
          <RefreshCw
            class="btn-icon"
            :class="{ spinning: loading }"
          />
          查询
        </button>
      </div>
    </div>

    <div class="table-container">
      <LoadingState
        v-if="loading"
        text="正在加载审计日志..."
      />
      <ErrorState
        v-else-if="errorMessage"
        :error="errorMessage"
        @retry="loadAuditEvents"
      />
      <EmptyState
        v-else-if="events.length === 0"
        title="暂无符合条件的审计日志"
      />

      <table
        v-else
        class="data-table"
      >
        <thead>
          <tr>
            <th>时间戳 (UTC)</th>
            <th>操作者</th>
            <th>动作类型</th>
            <th>目标资源</th>
            <th>资源 ID</th>
            <th>追踪 Correlation ID</th>
            <th>操作明细</th>
            <th>查看</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="evt in events"
            :key="evt.audit_id"
          >
            <td class="time-col">
              {{ new Date(evt.timestamp).toLocaleString() }}
            </td>
            <td>
              <span class="actor-tag">{{ evt.actor_id }}</span>
            </td>
            <td>
              <span
                class="action-tag"
                :class="evt.action"
              >{{ evt.action }}</span>
            </td>
            <td>
              <span class="resource-tag">{{ evt.resource }}</span>
            </td>
            <td class="mono-col">
              {{ evt.resource_id || '--' }}
            </td>
            <td class="mono-col">
              {{ evt.correlation_id ? evt.correlation_id.substring(0, 12) + '...' : '--' }}
            </td>
            <td class="detail-col">
              {{ evt.detail }}
            </td>
            <td>
              <button
                class="btn btn-secondary btn-xs"
                @click="viewDetail(evt)"
              >
                <Eye class="btn-icon-xs" /> 详情
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Detail Modal -->
    <div
      v-if="selectedEvent"
      class="modal-overlay"
    >
      <div class="modal-card">
        <div class="modal-header">
          <h3>审计事件详情</h3>
        </div>
        <div class="modal-body">
          <div class="audit-meta-grid">
            <div class="meta-row">
              <span class="meta-label">事件 ID:</span><span class="meta-val mono">{{ selectedEvent.audit_id }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">发生时间:</span><span class="meta-val">{{ new Date(selectedEvent.timestamp).toISOString() }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">机构 / 租户:</span><span class="meta-val mono">{{ selectedEvent.organization_id }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">操作者 ID:</span><span class="meta-val mono">{{ selectedEvent.actor_id }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">资源类型:</span><span class="meta-val">{{ selectedEvent.resource }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">资源 ID:</span><span class="meta-val mono">{{ selectedEvent.resource_id || '--' }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">变更动作:</span><span class="meta-val">{{ selectedEvent.action }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">状态变化:</span><span class="meta-val">{{ selectedEvent.before_state || '--' }} ➔ {{ selectedEvent.after_state || '--' }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">客户端 IP:</span><span class="meta-val mono">{{ selectedEvent.ip_address || '内部调用' }}</span>
            </div>
            <div class="meta-row">
              <span class="meta-label">Correlation ID:</span><span class="meta-val mono">{{ selectedEvent.correlation_id || '--' }}</span>
            </div>
          </div>
          <div
            v-if="Object.keys(selectedEvent.changes).length > 0"
            class="changes-box mt-2"
          >
            <span class="meta-label">字段修改快照:</span>
            <pre class="json-code">{{ JSON.stringify(selectedEvent.changes, null, 2) }}</pre>
          </div>
        </div>
        <div class="modal-footer">
          <button
            class="btn btn-primary"
            @click="selectedEvent = null"
          >
            关闭
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.audit-view {
  display: flex;
  flex-direction: column;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.header-icon {
  width: 1.25rem;
  height: 1.25rem;
}

.count-badge {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.header-filters {
  display: flex;
  gap: 0.5rem;
}

.filter-input {
  width: 160px;
  font-size: 0.8125rem;
}

.filter-select {
  width: 150px;
  font-size: 0.8125rem;
}

.table-container {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  font-size: 0.8125rem;
}

.data-table th {
  background-color: var(--bg-subtle);
  padding: 0.75rem 1rem;
  font-weight: 600;
  color: var(--text-muted);
  font-size: 0.75rem;
  border-bottom: 1px solid var(--border-color);
}

.data-table td {
  padding: 0.75rem 1rem;
  border-bottom: 1px solid var(--border-color);
}

.time-col {
  font-size: 0.75rem;
  color: var(--text-muted);
  white-space: nowrap;
}

.actor-tag {
  background-color: var(--primary-50);
  color: var(--primary-800);
  padding: 0.15rem 0.4rem;
  border-radius: 4px;
  font-family: var(--font-mono);
  font-size: 0.75rem;
}

.action-tag {
  padding: 0.15rem 0.45rem;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 600;
}

.action-tag.create { background-color: var(--color-success-bg); color: var(--color-success-text); }
.action-tag.update { background-color: var(--color-info-bg); color: var(--color-info-text); }
.action-tag.state_transition { background-color: var(--primary-100); color: var(--primary-800); }
.action-tag.delete { background-color: var(--color-critical-bg); color: var(--color-critical-text); }
.action-tag.read { background-color: var(--bg-subtle); color: var(--text-secondary); }

.resource-tag {
  font-family: var(--font-mono);
  font-size: 0.75rem;
  color: var(--text-secondary);
}

.mono-col {
  font-family: var(--font-mono);
  font-size: 0.75rem;
  color: var(--text-muted);
}

.detail-col {
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audit-meta-grid {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  font-size: 0.8125rem;
}

.meta-row {
  display: flex;
  justify-content: space-between;
}

.meta-label {
  color: var(--text-muted);
  font-weight: 500;
}

.meta-val {
  font-weight: 600;
  color: var(--text-primary);
}

.mono {
  font-family: var(--font-mono);
}

.json-code {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  padding: 0.75rem;
  border-radius: var(--radius-sm);
  font-family: var(--font-mono);
  font-size: 0.75rem;
  margin-top: 0.35rem;
  max-height: 160px;
  overflow-y: auto;
}

.btn-xs {
  padding: 0.25rem 0.5rem;
  font-size: 0.75rem;
}

.btn-icon-xs {
  width: 12px;
  height: 12px;
}

.btn-sm {
  padding: 0.35rem 0.75rem;
  font-size: 0.8125rem;
}

.btn-icon {
  width: 14px;
  height: 14px;
}

.spinning {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
