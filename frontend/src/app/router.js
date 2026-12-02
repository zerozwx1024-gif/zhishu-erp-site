import { createRouter, createWebHashHistory } from 'vue-router'

const router = createRouter({
  // GitHub Pages cannot provide an SPA fallback for deep links.
  history: createWebHashHistory(),
  routes: [],
})

export default router
