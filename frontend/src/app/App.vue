<script setup>
import { useRoute } from 'vue-router'

import AppLayout from './layout/AppLayout.vue'

const route = useRoute()
</script>

<template>
  <router-view v-if="route.meta.public" />
  <AppLayout v-else />
</template>
