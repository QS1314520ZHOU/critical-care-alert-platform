<script setup lang="ts">
import { onMounted, computed } from 'vue'
import { Bell, Check, CheckCheck, RefreshCw } from 'lucide-vue-next'
import { useNotificationStore } from '../stores/notifications'
import RiskBadge from '../components/common/RiskBadge.vue'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'

const store = useNotificationStore()

onMounted(async () => {
  await store.loadNotifications()
})

const filteredNotifications = computed(() => {
  return (store.notifications || []).filter((n) => {
    if (store.activeFilter === 'unread') return !n.is_read
    if (store.activeFilter === 'critical') return n.severity === 'critical'
    return true
  })
})
</script>

<template>
  <div class="notification-view card">
    <div class="card-header">
      <div class="header-title">
        <Bell class="header-icon" />
        <h3>全院站内预警通知中心</h3>
        <span
          v-if="store.unreadCount > 0"
          class="unread-pill"
        >{{ store.unreadCount }} 条未读</span>
      </div>

      <div class="header-filters">
        <div class="filter-pills">
          <button
            class="pill-btn"
            :class="{ active: store.activeFilter === 'all' }"
            @click="store.activeFilter = 'all'"
          >
            全部
          </button>
          <button
            class="pill-btn"
            :class="{ active: store.activeFilter === 'unread' }"
            @click="store.activeFilter = 'unread'"
          >
            未读
          </button>
          <button
            class="pill-btn"
            :class="{ active: store.activeFilter === 'critical' }"
            @click="store.activeFilter = 'critical'"
          >
            极危重
          </button>
        </div>

        <button
          class="btn btn-secondary btn-sm"
          @click="store.loadNotifications"
        >
          <RefreshCw
            class="btn-icon"
            :class="{ spinning: store.loading }"
          />
          刷新
        </button>
      </div>
    </div>

    <div class="notification-list-container">
      <LoadingState
        v-if="store.loading"
        text="正在加载通知..."
      />
      <EmptyState
        v-else-if="filteredNotifications.length === 0"
        title="暂无通知记录"
      />

      <div
        v-else
        class="notification-list"
      >
        <div
          v-for="item in filteredNotifications"
          :key="item.notification_id"
          class="notification-item"
          :class="{ unread: !item.is_read }"
        >
          <div class="item-left">
            <RiskBadge :severity="item.severity" />
            <div class="item-body">
              <div class="title-row">
                <h4 class="item-title">
                  {{ item.title }}
                </h4>
                <span class="patient-id-tag">患者: {{ item.patient_id }}</span>
              </div>
              <p class="item-content">
                {{ item.content }}
              </p>
              <span class="item-time">{{ new Date(item.created_at).toLocaleString() }}</span>
            </div>
          </div>

          <div class="item-actions">
            <button
              v-if="!item.is_read"
              class="btn btn-secondary btn-xs"
              @click="store.markAsRead(item.notification_id)"
            >
              <Check class="btn-icon-xs" /> 标为已读
            </button>
            <button
              v-if="!item.is_acknowledged"
              class="btn btn-primary btn-xs"
              @click="store.acknowledge(item.notification_id)"
            >
              <CheckCheck class="btn-icon-xs" /> 确认接收
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.notification-view {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 120px);
}

.header-title {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.header-icon {
  width: 1.25rem;
  height: 1.25rem;
  color: var(--primary-600);
}

.unread-pill {
  background-color: var(--color-critical);
  color: #ffffff;
  font-size: 0.75rem;
  padding: 0.15rem 0.5rem;
  border-radius: var(--radius-full);
  font-weight: 700;
}

.header-filters {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.filter-pills {
  display: flex;
  gap: 0.35rem;
  background-color: var(--bg-subtle);
  padding: 0.25rem;
  border-radius: var(--radius-sm);
}

.pill-btn {
  background: none;
  border: none;
  padding: 0.25rem 0.75rem;
  font-size: 0.8125rem;
  border-radius: 4px;
  cursor: pointer;
  color: var(--text-secondary);
}

.pill-btn.active {
  background-color: var(--bg-card);
  color: var(--primary-600);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}

.notification-list-container {
  flex: 1;
  overflow-y: auto;
  padding: 1rem;
}

.notification-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.notification-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 1.25rem;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background-color: var(--bg-card);
  transition: all var(--transition-fast);
}

.notification-item.unread {
  border-left: 4px solid var(--primary-500);
  background-color: var(--primary-50);
}

.item-left {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  flex: 1;
}

.item-body {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.item-title {
  font-size: 0.9375rem;
  font-weight: 600;
}

.patient-id-tag {
  font-size: 0.75rem;
  color: var(--text-muted);
  font-family: var(--font-mono);
}

.item-content {
  font-size: 0.875rem;
  color: var(--text-secondary);
}

.item-time {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.item-actions {
  display: flex;
  gap: 0.5rem;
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
