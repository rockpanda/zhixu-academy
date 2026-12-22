<script setup lang="ts">
import UiIcon from './UiIcon.vue'
defineProps<{ message: string; icon?: string }>()
</script>

<template>
  <div class="empty">
    <UiIcon :name="icon || 'book'" />
    <p>{{ message }}</p>
    <slot />
  </div>
</template>
