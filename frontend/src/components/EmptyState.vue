<script setup lang="ts">
import UiIcon from './UiIcon.vue'
defineProps<{ message: string }>()
</script>

<template>
  <div class="empty">
    <UiIcon name="book" />
    <p>{{ message }}</p>
    <slot />
  </div>
</template>
