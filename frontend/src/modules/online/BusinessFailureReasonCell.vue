<script setup>
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";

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
const reasonElement = ref(null);
const truncated = ref(false);
let resizeObserver = null;

function measureTruncation() {
  const element = reasonElement.value;
  truncated.value = Boolean(
    element && element.scrollWidth > element.clientWidth + 1,
  );
}

onMounted(() => {
  if (typeof ResizeObserver !== "undefined" && reasonElement.value) {
    resizeObserver = new ResizeObserver(measureTruncation);
    resizeObserver.observe(reasonElement.value);
  }
  void nextTick(measureTruncation);
});

watch(reason, () => {
  void nextTick(measureTruncation);
});

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  resizeObserver = null;
});
</script>

<template>
  <el-tooltip
    :content="reason"
    :disabled="!reason || !truncated"
    effect="light"
    placement="top"
    popper-class="business-failure-reason-tooltip"
  >
    <span ref="reasonElement" class="business-failure-reason">
      {{ reason }}
    </span>
  </el-tooltip>
</template>
