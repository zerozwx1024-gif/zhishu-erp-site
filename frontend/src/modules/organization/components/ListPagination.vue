<script setup>
import zhCn from 'element-plus/es/locale/lang/zh-cn'

const props = defineProps({
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
})

const emit = defineEmits(['update:page', 'update:pageSize'])

function handlePageChange(value) {
  emit('update:page', Number(value))
}

function handlePageSizeChange(value) {
  if (props.page !== 1) {
    emit('update:page', 1)
  }
  emit('update:pageSize', Number(value))
}
</script>

<template>
  <div class="list-pagination">
    <el-config-provider :locale="zhCn">
      <el-pagination
        :current-page="page"
        :page-size="pageSize"
        :total="total"
        :page-sizes="[20, 50, 100, 200]"
        :pager-count="7"
        :hide-on-single-page="false"
        layout="total, prev, pager, next, sizes, jumper"
        background
        @current-change="handlePageChange"
        @size-change="handlePageSizeChange"
      />
    </el-config-provider>
  </div>
</template>
