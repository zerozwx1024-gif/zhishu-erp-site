<script setup>
defineProps({
  loading: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["retry"]);
</script>

<template>
  <div class="online-filter-options-notice" role="status">
    <span>筛选项未完整加载，当前仅显示已加载商品中的选项。</span>
    <button
      type="button"
      class="online-filter-options-retry"
      :disabled="loading"
      @click="emit('retry')"
    >
      {{ loading ? "正在重试…" : "重试" }}
    </button>
  </div>
</template>

<style scoped>
.online-filter-options-notice {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 28px;
  padding: 3px 8px;
  color: #8a5a00;
  font-size: 12px;
  background: #fff7e6;
  border: 1px solid #ffd591;
  border-radius: 4px;
}

.online-filter-options-retry {
  padding: 0;
  color: #1677ff;
  font: inherit;
  background: transparent;
  border: 0;
  cursor: pointer;
}

.online-filter-options-retry:disabled {
  color: #8c8c8c;
  cursor: wait;
}
</style>
