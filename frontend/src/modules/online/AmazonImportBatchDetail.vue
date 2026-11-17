<script setup>
import { ElMessage } from "element-plus";
import { computed, nextTick, ref, watch } from "vue";

import { fetchAmazonImportItems } from "./online.api";
import { normalizeAmazonImportItem } from "./import-record";

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  batch: {
    type: Object,
    default: null,
  },
});

const emit = defineEmits(["update:modelValue"]);

const resultType = ref("all");
const page = ref(1);
const pageSize = ref(200);
const rows = ref([]);
const total = ref(0);
const loading = ref(false);
let requestSequence = 0;
let initializing = false;

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit("update:modelValue", value),
});
const resultOptions = computed(() => [
  { value: "all", label: "全部", count: props.batch?.totalCount },
  { value: "created", label: "新增", count: props.batch?.createdCount },
  { value: "updated", label: "更新", count: props.batch?.updatedCount },
  { value: "failed", label: "失败", count: props.batch?.failedCount },
]);
const detailColumns = computed(() => {
  const columns = [];
  const seen = new Set();
  for (const row of rows.value) {
    for (const label of Object.keys(row.data)) {
      if (seen.has(label)) continue;
      seen.add(label);
      columns.push(label);
    }
  }
  return columns;
});

watch(
  [() => props.modelValue, () => props.batch?.id],
  ([isVisible]) => {
    if (!isVisible) return;
    initializing = true;
    resultType.value = "all";
    page.value = 1;
    loadItems();
    nextTick(() => {
      initializing = false;
    });
  },
);

watch(resultType, () => {
  if (!props.modelValue || initializing) return;
  if (page.value !== 1) {
    page.value = 1;
    return;
  }
  loadItems();
});

watch([page, pageSize], () => {
  if (!initializing) loadItems();
});

function columnWidth(label) {
  if (/标题|五点|关键词|ST词|其他|品牌/.test(label)) return 220;
  if (/图片链接|ASIN|原链接/.test(label)) return 170;
  return 130;
}

async function loadItems() {
  if (!props.modelValue || !props.batch?.id) return;
  const request = ++requestSequence;
  loading.value = true;
  try {
    const data = await fetchAmazonImportItems({
      batchId: props.batch.id,
      result: resultType.value,
      page: page.value,
      pageSize: pageSize.value,
    });
    if (request !== requestSequence) return;
    rows.value = data.results.map(normalizeAmazonImportItem);
    total.value = data.count;
  } catch (error) {
    if (request !== requestSequence) return;
    rows.value = [];
    total.value = 0;
    ElMessage.warning(
      error?.response?.data?.detail || "当前批次明细暂时无法加载",
    );
  } finally {
    if (request === requestSequence) loading.value = false;
  }
}
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="`导入明细 · ${batch?.batchNo || ''}`"
    width="1420px"
    class="import-batch-detail-dialog"
    align-center
    destroy-on-close
    :close-on-click-modal="false"
  >
    <div class="import-batch-detail">
      <div class="import-batch-detail__toolbar">
        <el-radio-group
          v-model="resultType"
          class="import-batch-detail__modes"
        >
          <el-radio-button
            v-for="option in resultOptions"
            :key="option.value"
            :value="option.value"
          >
            {{ option.label }} {{ option.count ?? 0 }}
          </el-radio-button>
        </el-radio-group>
        <span>
          {{ batch?.fileName || "-" }} · {{ batch?.importedAt || "-" }}
        </span>
      </div>

      <el-table
        v-loading="loading"
        :data="rows"
        row-key="id"
        border
        max-height="60vh"
        scrollbar-always-on
        empty-text="当前分类暂无导入明细"
      >
        <el-table-column
          prop="rowNumber"
          label="行号"
          width="76"
          fixed="left"
          align="center"
        />
        <el-table-column
          prop="outcomeLabel"
          label="结果"
          width="86"
          fixed="left"
          align="center"
        >
          <template #default="{ row }">
            <el-tag :type="row.outcomeType" effect="plain">
              {{ row.outcomeLabel }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          v-for="label in detailColumns"
          :key="label"
          :label="label"
          :width="columnWidth(label)"
        >
          <template #default="{ row }">
            {{ row.data[label] ?? "-" }}
          </template>
        </el-table-column>
        <el-table-column
          prop="errorDetail"
          label="失败反馈"
          min-width="360"
          fixed="right"
          class-name="import-error-detail-cell"
        >
          <template #default="{ row }">
            <div
              v-if="row.errorDetails.length"
              class="import-error-detail-list"
            >
              <div
                v-for="(message, index) in row.errorDetails"
                :key="`${row.id}-${index}`"
              >
                {{ message }}
              </div>
            </div>
            <span v-else>-</span>
          </template>
        </el-table-column>
      </el-table>

      <div class="import-batch-detail__footer">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[100, 200, 500, 1000]"
          :pager-count="7"
          :hide-on-single-page="false"
          layout="total, prev, pager, next, sizes"
          background
        />
      </div>
    </div>
    <template #footer>
      <el-button @click="visible = false">
        关闭
      </el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.import-batch-detail {
  min-width: 0;
}

.import-batch-detail__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 12px;
}

.import-batch-detail__toolbar > span {
  min-width: 0;
  overflow: hidden;
  color: #7a8699;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.import-batch-detail__footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.import-error-detail-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  line-height: 1.5;
  white-space: normal;
}

.import-batch-detail :deep(.import-error-detail-cell .cell) {
  height: auto;
  max-height: none;
  line-height: 1.5;
  white-space: normal;
}

@media (max-width: 900px) {
  .import-batch-detail__toolbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .import-batch-detail__modes {
    display: flex;
    flex-wrap: wrap;
  }
}
</style>

<style>
.import-batch-detail-dialog {
  max-width: calc(100vw - 32px);
}
</style>
