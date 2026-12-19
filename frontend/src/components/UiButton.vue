<script setup lang="ts">
import UiIcon from './UiIcon.vue'
defineProps<{ primary?: boolean; danger?: boolean; type?: "button" | "submit"; disabled?: boolean; icon?: string }>()
defineEmits<{ click: [event: MouseEvent] }>()
</script>

<template>
  <button :type="type || 'button'" class="btn" :class="{ primary, danger }" :data-danger="danger || undefined" :disabled="disabled" @click="$emit('click', $event)">
    <UiIcon v-if="icon" :name="icon" />
    <slot />
  </button>
</template>
