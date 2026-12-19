<script setup lang="ts">
defineProps<{ tone?: 'info' | 'warn' | 'danger' }>()
</script>

<template>
  <div class="ui-banner" :class="`is-${tone || 'info'}`" :role="tone === 'danger' ? 'alert' : 'status'"><slot /></div>
</template>
