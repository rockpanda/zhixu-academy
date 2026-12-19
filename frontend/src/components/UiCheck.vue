<script setup lang="ts">
defineProps<{ label: string; detail?: string; disabled?: boolean; permission?: boolean }>()
const model = defineModel<boolean>({ required: true })
</script>
<template>
  <label :class="permission ? 'permission-option' : 'check'">
    <input v-model="model" type="checkbox" :disabled="disabled" />
    <span v-if="permission"><strong>{{ label }}</strong><small v-if="detail">{{ detail }}</small></span><template v-else>{{ label }}</template>
  </label>
</template>
