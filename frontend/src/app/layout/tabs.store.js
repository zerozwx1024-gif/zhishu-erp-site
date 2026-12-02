import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

import { onlineTables } from '@/modules/online/online.config'

const STORAGE_KEY = 'erp_open_tabs'
const ONLINE_TAB_TITLES = new Map(
  onlineTables.flatMap((table) =>
    table.sheets
      .filter((sheet) => sheet.placement !== 'dialog')
      .map((sheet) => [
        `/online/${table.key}/${sheet.key}`,
        `${table.title} · ${sheet.name}`,
      ]),
  ),
)
const ONLINE_TAB_PATHS = new Set(ONLINE_TAB_TITLES.keys())

export const HOME_TAB = { path: '/home', title: '首页' }

function normalizeTabs(value) {
  const list = Array.isArray(value) ? value : []
  const rest = list
    .filter(
      (tab) =>
        tab &&
        typeof tab.path === 'string' &&
        tab.path !== HOME_TAB.path &&
        tab.path !== '/' &&
        (!tab.path.startsWith('/online/') || ONLINE_TAB_PATHS.has(tab.path)),
    )
    .map((tab) => {
      const title = ONLINE_TAB_TITLES.get(tab.path)
      return title ? { ...tab, title } : tab
    })
  return [{ ...HOME_TAB }, ...rest]
}

function readTabs() {
  try {
    return normalizeTabs(JSON.parse(sessionStorage.getItem(STORAGE_KEY) || '[]'))
  } catch {
    return [{ ...HOME_TAB }]
  }
}

export const useTabsStore = defineStore('tabs', () => {
  const tabs = ref(readTabs())

  watch(
    tabs,
    (value) => {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value))
    },
    { deep: true },
  )

  function addTab(tab) {
    if (!tab?.path || tab.path === HOME_TAB.path) return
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
    sessionStorage.removeItem(STORAGE_KEY)
  }

  return { tabs, addTab, removeTab, reset }
})
