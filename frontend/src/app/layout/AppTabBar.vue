<script setup>
import { nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AccountMenu from './AccountMenu.vue'
import { HOME_TAB, useTabsStore } from './tabs.store'

const route = useRoute()
const router = useRouter()
const tabs = useTabsStore()
const activeTabName = ref(route.path)

watch(
  () => route.path,
  async (path) => {
    if (route.meta.public || !route.meta.title) return
    tabs.addTab({ path, title: route.meta.title })
    await nextTick()
    activeTabName.value = path
  },
  { immediate: true, flush: 'post' },
)

function handleTabChange(path) {
  if (!path) return
  activeTabName.value = path
  if (path !== route.path) router.push(path)
}

function handleTabRemove(path) {
  const nextPath = tabs.removeTab(path)
  if (route.path === path) router.push(nextPath || '/')
}
</script>

<template>
  <div class="tab-bar">
    <el-tabs
      :model-value="activeTabName"
      type="card"
      class="page-tabs"
      @tab-change="handleTabChange"
      @tab-remove="handleTabRemove"
    >
      <el-tab-pane
        v-for="tab in tabs.tabs"
        :key="tab.path"
        :name="tab.path"
        :label="tab.title"
        :closable="tab.path !== HOME_TAB.path"
      />
    </el-tabs>

    <AccountMenu />
  </div>
</template>
