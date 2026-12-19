<script setup lang="ts">
import UiIcon from './UiIcon.vue'
defineProps<{ label: string; placeholder?: string; catalog?: boolean }>()
const model = defineModel<string>({ required: true })
</script>
<template>
  <div class="filter-query" :class="catalog ? 'catalog-search' : 'list-search'">
    <UiIcon name="search" />
    <input v-model="model" type="search" :aria-label="label" :placeholder="placeholder || label" autocomplete="off" />
  </div>
</template>
