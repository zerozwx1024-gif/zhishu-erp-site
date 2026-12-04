<script setup>
defineProps({
  error: {
    type: Object,
    default: null,
  },
})

function reloadPage() {
  window.location.reload()
}
</script>

<template>
  <div class="online-table-async-error" role="alert">
    <strong>页面资源加载失败</strong>
    <span>{{ error?.message || "请检查网络后重新加载" }}</span>
    <el-button size="small" type="primary" @click="reloadPage">
      重新加载
    </el-button>
  </div>
</template>

<style scoped>
.online-table-async-error {
  display: flex;
  width: 100%;
  min-height: 320px;
  height: 100%;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 10px;
  padding: 24px;
  color: var(--erp-color-text-secondary);
  background: var(--erp-color-surface);
  font-size: 12px;
  text-align: center;
}

.online-table-async-error strong {
  color: var(--erp-color-text);
  font-size: 15px;
}
</style>
