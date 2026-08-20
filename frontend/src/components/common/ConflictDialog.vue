<script setup lang="ts">
defineProps<{
  visible: boolean
  title?: string
  message?: string
  currentVersion?: number
  expectedVersion?: number
}>()

defineEmits<{
  (e: 'resolve-conflict'): void
  (e: 'cancel'): void
}>()
</script>

<template>
  <div
    v-if="visible"
    class="modal-overlay"
  >
    <div class="modal-card">
      <div class="modal-header">
        <h3 class="modal-title">
          ⚠️ {{ title || '数据版本并发冲突' }}
        </h3>
      </div>
      <div class="modal-body">
        <p class="modal-desc">
          {{ message || '当前记录已被其他医护人员或后台任务更新，提交的操作已终止以避免数据覆盖。' }}
        </p>
        <div
          v-if="currentVersion !== undefined"
          class="version-badge"
        >
          <span>当前数据库版本: v{{ currentVersion }}</span>
          <span>提交期望版本: v{{ expectedVersion }}</span>
        </div>
      </div>
      <div class="modal-footer">
        <button
          class="btn btn-secondary"
          @click="$emit('cancel')"
        >
          取消操作
        </button>
        <button
          class="btn btn-primary"
          @click="$emit('resolve-conflict')"
        >
          拉取最新数据并重试
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background-color: rgba(15, 23, 42, 0.6);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 999;
}

.modal-card {
  background-color: var(--bg-card);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-color);
  box-shadow: var(--shadow-xl);
  max-width: 28rem;
  width: 90%;
  overflow: hidden;
}

.modal-header {
  padding: 1.25rem;
  border-bottom: 1px solid var(--border-color);
}

.modal-title {
  font-size: 1.125rem;
  color: var(--color-high);
}

.modal-body {
  padding: 1.25rem;
}

.modal-desc {
  font-size: 0.875rem;
  color: var(--text-secondary);
  line-height: 1.6;
}

.version-badge {
  display: flex;
  justify-content: space-between;
  margin-top: 1rem;
  padding: 0.5rem 0.75rem;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  font-family: var(--font-mono);
  font-size: 0.75rem;
  color: var(--text-muted);
}

.modal-footer {
  padding: 1rem 1.25rem;
  background-color: var(--bg-subtle);
  border-top: 1px solid var(--border-color);
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}
</style>
