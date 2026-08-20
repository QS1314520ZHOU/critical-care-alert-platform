<script setup lang="ts">
import { computed } from 'vue'
import { Sun, Moon, Building2, User, Play } from 'lucide-vue-next'
import { useAuthStore } from '../../stores/auth'
import { useWorkbenchStore } from '../../stores/workbench'
import { demoApi } from '../../api'

const authStore = useAuthStore()
const workbenchStore = useWorkbenchStore()

const roleDisplay = computed(() => {
  if (authStore.isAdmin) return '系统管理员'
  if (authStore.isClinician) return '主治医师'
  if (authStore.isNurse) return '责任护士'
  return '临床医护'
})

async function triggerReplay(scenario: string) {
  try {
    await demoApi.replay(scenario)
    await workbenchStore.fetchPatients()
    await workbenchStore.fetchEvents()
  } catch (err) {
    console.error('Failed to replay scenario:', err)
  }
}
</script>

<template>
  <header class="app-header">
    <div class="header-left">
      <div class="org-context">
        <Building2 class="header-icon" />
        <span class="org-name">{{ authStore.organizationId }}</span>
        <span class="divider">/</span>
        <span class="facility-name">{{ authStore.facilityId }}</span>
      </div>
    </div>

    <div class="header-right">
      <!-- Demo Replay Quick Actions -->
      <div class="demo-actions">
        <span class="demo-label">金标准回放:</span>
        <button
          class="btn-demo"
          @click="triggerReplay('classic_deterioration')"
        >
          <Play class="btn-icon" /> 恶化患者
        </button>
        <button
          class="btn-demo"
          @click="triggerReplay('transient_spike')"
        >
          <Play class="btn-icon" /> 假阳性毛刺
        </button>
      </div>

      <!-- Theme Switcher -->
      <button
        class="icon-btn"
        :title="authStore.isDark ? '切换亮色模式' : '切换暗色模式'"
        @click="authStore.toggleTheme"
      >
        <Sun
          v-if="authStore.isDark"
          class="header-icon"
        />
        <Moon
          v-else
          class="header-icon"
        />
      </button>

      <!-- User Profile -->
      <div class="user-pill">
        <div class="user-avatar">
          <User class="avatar-icon" />
        </div>
        <div class="user-meta">
          <span class="user-name">{{ authStore.actorId }}</span>
          <span class="user-role">{{ roleDisplay }}</span>
        </div>
      </div>
    </div>
  </header>
</template>

<style scoped>
.app-header {
  height: 60px;
  background-color: var(--bg-card);
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 1.5rem;
  flex-shrink: 0;
  box-shadow: var(--shadow-sm);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.org-context {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--text-secondary);
  background-color: var(--bg-subtle);
  padding: 0.35rem 0.75rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-color);
}

.divider {
  color: var(--text-muted);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 1.25rem;
}

.demo-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background-color: var(--primary-50);
  border: 1px solid var(--primary-200);
  padding: 0.25rem 0.6rem;
  border-radius: var(--radius-sm);
}

.demo-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--primary-800);
}

.btn-demo {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  background-color: #ffffff;
  border: 1px solid var(--primary-300);
  border-radius: 4px;
  color: var(--primary-700);
  cursor: pointer;
  font-weight: 500;
  transition: all var(--transition-fast);
}

.btn-demo:hover {
  background-color: var(--primary-100);
}

.btn-icon {
  width: 12px;
  height: 12px;
}

.icon-btn {
  background: none;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0.5rem;
  border-radius: var(--radius-sm);
  transition: background-color var(--transition-fast);
}

.icon-btn:hover {
  background-color: var(--bg-subtle);
  color: var(--text-primary);
}

.header-icon {
  width: 1.125rem;
  height: 1.125rem;
}

.user-pill {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  padding: 0.25rem 0.5rem;
  border-radius: var(--radius-sm);
}

.user-avatar {
  width: 2rem;
  height: 2rem;
  border-radius: 50%;
  background-color: var(--primary-100);
  color: var(--primary-700);
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-icon {
  width: 1.125rem;
  height: 1.125rem;
}

.user-meta {
  display: flex;
  flex-direction: column;
}

.user-name {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text-primary);
  line-height: 1.2;
}

.user-role {
  font-size: 0.6875rem;
  color: var(--text-muted);
}
</style>
