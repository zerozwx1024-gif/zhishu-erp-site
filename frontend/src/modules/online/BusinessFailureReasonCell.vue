<script setup>
import { computed } from "vue";

import { businessResultFailureReason } from "./online-business-result";

const props = defineProps({
  row: {
    type: Object,
    default: () => ({}),
  },
  kind: {
    type: String,
    required: true,
  },
});

const reason = computed(() =>
  businessResultFailureReason(props.row, props.kind),
);
</script>

<template>
  <el-tooltip
    v-if="reason"
    :content="reason"
    effect="light"
    placement="top"
    popper-class="business-failure-reason-tooltip"
  >
    <span class="business-failure-reason">{{ reason }}</span>
  </el-tooltip>
  <span v-else class="business-failure-reason is-empty" />
</template>
