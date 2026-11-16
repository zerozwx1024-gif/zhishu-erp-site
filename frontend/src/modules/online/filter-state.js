export function mergeFilterState(target, nextFilters) {
  if (!target || typeof target !== 'object') return target
  Object.assign(target, nextFilters || {})
  return target
}
