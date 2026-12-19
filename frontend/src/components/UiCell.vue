<script setup lang="ts">
defineProps<{ label?: string }>()
</script>
<template><td role="cell"><span v-if="label" class="mobile-cell-label" aria-hidden="true">{{ label }}</span><div class="mobile-cell-content"><slot /></div></td></template>
