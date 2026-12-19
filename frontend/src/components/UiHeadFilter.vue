<script setup lang="ts">
defineProps<{ label: string; choices: { value: string; label: string }[]; active?: boolean; library?: boolean }>()
const model = defineModel<string>({ required: true })
</script>
<template>
  <span class="head-filter" :class="{ 'is-active': active }">
    <span class="head-filter-text">{{ choices.find(choice => choice.value === model)?.label || label }}</span>
    <select :class="library ? 'library-head-filter' : 'account-head-filter'" v-model="model" :aria-label="label"><option v-for="choice in choices" :key="choice.value" :value="choice.value">{{ choice.label }}</option></select>
  </span>
</template>
