<script setup lang="ts">
defineProps<{
  error?: string | null
  detail?: string | null
}>()

defineEmits<{
  (e: 'retry'): void
}>()
</script>

<template>
  <div class="error-state">
    <div class="error-icon">
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width="40"
        height="40"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <circle
          cx="12"
          cy="12"
          r="10"
        />
        <line
          x1="12"
          y1="8"
          x2="12"
          y2="12"
        />
        <line
          x1="12"
          y1="16"
          x2="12.01"
          y2="16"
        />
      </svg>
    </div>
    <h4 class="error-title">
      {{ error || '加载数据时发生错误' }}
    </h4>
    <p
      v-if="detail"
      class="error-detail"
    >
      {{ detail }}
    </p>
    <button
      class="btn btn-secondary retry-btn"
      @click="$emit('retry')"
    >
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
        <path d="M21 3v5h-5" />
        <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
        <path d="M8 16H3v5" />
      </svg>
      重新加载
    </button>
  </div>
</template>

<style scoped>
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 3rem 1.5rem;
  text-align: center;
  background-color: var(--color-critical-bg);
  border: 1px solid var(--color-critical-border);
  border-radius: var(--radius-md);
  margin: 1rem 0;
}

.error-icon {
  color: var(--color-critical);
  margin-bottom: 0.5rem;
}

.error-title {
  font-size: 1rem;
  font-weight: 600;
  color: var(--color-critical-text);
  margin-bottom: 0.25rem;
}

.error-detail {
  font-size: 0.8125rem;
  color: var(--text-muted);
  max-width: 28rem;
  margin-bottom: 1rem;
}

.retry-btn {
  margin-top: 0.5rem;
}
</style>
