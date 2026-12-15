import { defineStore } from 'pinia'
import { ref } from 'vue'

import { onlineTables } from '@/modules/online/online.config'
import { onlineSectionForPath } from '@/modules/online/online.sections'

export const HOME_TAB = { path: '/home', title: '首页' }

function onlineTabMeta(path) {
  const info = onlineSectionForPath(path)
  if (!info) return null
  const table = onlineTables.find((item) => item.key === info.tableKey)
  if (!table) return null
  return {
    groupKey: info.groupKey,
    title: `${table.title} · ${info.section.label}`,
  }
}

function normalizeTabs(value) {
  const list = Array.isArray(value) ? value : []
  const normalized = [{ ...HOME_TAB }]
  const groupIndexes = new Map()

  for (const tab of list) {
    if (
      !tab ||
      typeof tab.path !== 'string' ||
      tab.path === HOME_TAB.path ||
      tab.path === '/'
    ) {
      continue
    }
    if (tab.path.startsWith('/online/')) {
      const meta = onlineTabMeta(tab.path)
      if (!meta) continue
      const next = { path: tab.path, ...meta }
      if (groupIndexes.has(meta.groupKey)) {
        normalized[groupIndexes.get(meta.groupKey)] = next
      } else {
        groupIndexes.set(meta.groupKey, normalized.length)
        normalized.push(next)
      }
      continue
    }
    normalized.push({ path: tab.path, title: tab.title })
  }

  return normalized
}

export const useTabsStore = defineStore('tabs', () => {
  const tabs = ref([{ ...HOME_TAB }])

  function addTab(tab) {
    if (!tab?.path || tab.path === HOME_TAB.path) return
    const meta = onlineTabMeta(tab.path)
    if (meta) {
      const existing = tabs.value.find(
        (item) => item.groupKey === meta.groupKey,
      )
      if (existing) {
        existing.path = tab.path
        existing.title = meta.title
        return
      }
      tabs.value.push({
        path: tab.path,
        title: meta.title,
        groupKey: meta.groupKey,
      })
      return
    }
    const existing = tabs.value.find((item) => item.path === tab.path)
    if (existing) {
      if (tab.title && existing.title !== tab.title) existing.title = tab.title
      return
    }
    tabs.value.push({ path: tab.path, title: tab.title })
  }

  function removeTab(path) {
    if (path === HOME_TAB.path) return null
    const index = tabs.value.findIndex((item) => item.path === path)
    if (index === -1) return null
    tabs.value.splice(index, 1)
    return tabs.value[Math.min(index, tabs.value.length - 1)]?.path || HOME_TAB.path
  }

  function reset() {
    tabs.value = [{ ...HOME_TAB }]
  }

  return { tabs, addTab, removeTab, reset }
}, {
  persist: {
    key: 'erp_open_tabs',
    storage: sessionStorage,
    // Only navigation labels are persisted. Authentication stays in the
    // dedicated session helper and is deliberately excluded from Pinia state.
    pick: ['tabs'],
    afterHydrate: ({ store }) => {
      store.tabs = normalizeTabs(store.tabs)
    },
  },
})
