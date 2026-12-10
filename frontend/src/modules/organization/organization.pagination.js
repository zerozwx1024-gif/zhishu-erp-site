import { computed, ref, watch } from 'vue'

export const ORGANIZATION_PAGE_SIZE = 100
export const ORGANIZATION_PAGE_SIZES = [100, 200, 500, 1000]

export function useClientPagination(source, defaultPageSize = 20) {
  const currentPage = ref(1)
  const pageSize = ref(defaultPageSize)

  const total = computed(() => source.value.length)
  const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)))
  const pagedRows = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    return source.value.slice(start, start + pageSize.value)
  })

  watch(source, () => {
    currentPage.value = 1
  }, { flush: 'sync' })

  watch(pageSize, () => {
    currentPage.value = 1
  })

  watch(pageCount, (count) => {
    if (currentPage.value > count) currentPage.value = count
  })

  return {
    currentPage,
    pageSize,
    total,
    pageCount,
    pagedRows,
  }
}
