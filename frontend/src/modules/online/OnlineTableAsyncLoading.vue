<template>
  <div
    class="online-table-async-loading"
    role="status"
    aria-live="polite"
  >
    <span class="online-table-async-loading__spinner"></span>
    <strong>正在加载页面…</strong>
    <span>请稍候</span>
  </div>
</template>

<style scoped>
.online-table-async-loading {
  display: flex;
  width: 100%;
  min-height: 320px;
  height: 100%;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 10px;
  color: var(--erp-color-text-muted);
  background: var(--erp-color-surface);
  font-size: 12px;
}

.online-table-async-loading strong {
  color: var(--erp-color-text-secondary);
  font-size: 14px;
  font-weight: 500;
}

.online-table-async-loading__spinner {
  width: 26px;
  height: 26px;
  border: 2px solid var(--erp-color-border);
  border-top-color: var(--erp-color-primary);
  border-radius: 50%;
  animation: online-table-loading-spin 0.8s linear infinite;
}

@keyframes online-table-loading-spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
