export const PRODUCT_BASE_FILTER_CONFIG = Object.freeze([
  { key: 'importDate', label: '导入日期' },
  { key: 'ownerName', label: '归属人' },
  { key: 'department', label: '部门' },
  { key: 'groupName', label: '组名' },
  { key: 'store', label: '店铺' },
  { key: 'country', label: '国家' },
])

export function productFilterConfig(extraFilters = []) {
  return [...PRODUCT_BASE_FILTER_CONFIG, ...extraFilters]
}

export function productBaseFilterState() {
  return Object.fromEntries(
    PRODUCT_BASE_FILTER_CONFIG.map(({ key }) => [key, '']),
  )
}
