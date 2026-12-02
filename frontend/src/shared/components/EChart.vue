<script setup>
import { BarChart, LineChart, PieChart } from "echarts/charts";
import {
  AriaComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from "echarts/components";
import { init, use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import {
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";

use([
  AriaComponent,
  BarChart,
  CanvasRenderer,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  LineChart,
  PieChart,
  TooltipComponent,
]);

const props = defineProps({
  option: {
    type: Object,
    required: true,
  },
  height: {
    type: Number,
    default: 320,
  },
});

const chartElement = ref(null);
let chart = null;
let resizeObserver = null;

function renderChart() {
  if (!chart) return;
  chart.setOption(props.option, {
    notMerge: true,
    lazyUpdate: true,
  });
}

function resizeChart() {
  chart?.resize();
}

onMounted(async () => {
  await nextTick();
  if (!chartElement.value) return;
  chart = init(chartElement.value, null, { renderer: "canvas" });
  renderChart();
  if (typeof ResizeObserver !== "undefined") {
    resizeObserver = new ResizeObserver(resizeChart);
    resizeObserver.observe(chartElement.value);
  } else {
    window.addEventListener("resize", resizeChart);
  }
});

watch(
  () => props.option,
  async () => {
    await nextTick();
    renderChart();
  },
  { deep: true },
);

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  window.removeEventListener("resize", resizeChart);
  chart?.dispose();
  chart = null;
});
</script>

<template>
  <div
    ref="chartElement"
    class="echart-container"
    :style="{ height: `${height}px` }"
    role="img"
  />
</template>

<style scoped>
.echart-container {
  width: 100%;
  min-width: 0;
}
</style>
