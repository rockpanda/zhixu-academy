<script setup lang="ts">
defineProps<{ label: string; hint?: string }>()
</script>
<template><label class="field">{{ label }}<slot /><small v-if="hint">{{ hint }}</small></label></template>
