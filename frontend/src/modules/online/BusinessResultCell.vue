<script setup>
import { computed } from "vue";

import { businessResultMeta } from "./online-business-result";
import { formatDateTimeSeconds } from "./online.date";

const props = defineProps({
  row: {
    type: Object,
    default: () => ({}),
  },
  kind: {
    type: String,
    required: true,
  },
  mode: {
    type: String,
    default: "compact",
  },
});

const meta = computed(() =>
  businessResultMeta(props.row, props.kind),
);
const timeText = computed(() =>
  meta.value.time
    ? formatDateTimeSeconds(meta.value.time)
    : "",
);
const tooltipText = computed(
  () => meta.value.reason || meta.value.detail || meta.value.label,
);
const tooltipDisabled = computed(
  () =>
    !meta.value.reason &&
    !meta.value.detail &&
    meta.value.label.length <= 16,
);
</script>

<template>
  <div
    class="business-result-cell"
    :class="[`is-${meta.type}`, `is-${mode}`]"
  >
    <el-tooltip
      :content="tooltipText"
      :disabled="tooltipDisabled"
      placement="top"
    >
      <el-tag
        :type="meta.type"
        effect="plain"
        class="business-result-tag"
      >
        {{ meta.label }}
      </el-tag>
    </el-tooltip>
    <time
      v-if="timeText"
      class="business-result-time"
      :datetime="meta.time"
    >
      {{ timeText }}
    </time>
  </div>
</template>

<style scoped>
.business-result-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  flex-wrap: wrap;
  gap: 3px 6px;
  line-height: 1.3;
}

.business-result-tag {
  max-width: 100%;
  height: 22px;
  border-radius: 5px;
  font-size: 11px;
}

.business-result-tag :deep(.el-tag__content) {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.business-result-time {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.25;
  white-space: nowrap;
}

.business-result-cell.is-detail {
  width: 100%;
  align-items: flex-start;
  flex-direction: column;
  flex-wrap: nowrap;
  padding: 7px 9px;
  border-radius: 7px;
  background: var(--erp-color-surface-subtle);
}

.business-result-cell.is-detail .business-result-tag {
  height: auto;
  max-width: 100%;
  white-space: normal;
  line-height: 1.45;
}

.business-result-cell.is-detail
  .business-result-tag
  :deep(.el-tag__content) {
  overflow: visible;
  white-space: normal;
  overflow-wrap: anywhere;
}
</style>
