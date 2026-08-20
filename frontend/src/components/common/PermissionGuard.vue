<script setup lang="ts">
import { computed } from 'vue'
import { useAuthStore } from '../../stores/auth'

const props = defineProps<{
  permission?: string
  role?: string
  fallback?: boolean
}>()

const authStore = useAuthStore()

const allowed = computed(() => {
  if (props.role && !authStore.activeRoles.includes(props.role) && !authStore.isAdmin) {
    return false
  }
  if (props.permission && !authStore.hasPermission(props.permission)) {
    return false
  }
  return true
})
</script>

<template>
  <slot v-if="allowed" />
  <div
    v-else-if="fallback"
    class="permission-fallback"
  >
    <slot name="fallback">
      <span class="no-permission-text">暂无执行此操作的权限</span>
    </slot>
  </div>
</template>

<style scoped>
.permission-fallback {
  display: inline-block;
}

.no-permission-text {
  font-size: 0.75rem;
  color: var(--text-muted);
  font-style: italic;
}
</style>
