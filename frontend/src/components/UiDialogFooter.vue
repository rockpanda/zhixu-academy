<script setup lang="ts">
import UiButton from './UiButton.vue'
defineProps<{ label: string; busy?: boolean; disabled?: boolean; danger?: boolean }>()
const emit = defineEmits<{ cancel: [] }>()
</script>
<template>
  <div class="actions ui-dialog-footer">
    <UiButton :disabled="busy" @click="emit('cancel')">取消</UiButton>
    <UiButton type="submit" :primary="!danger" :danger="danger" :disabled="busy || disabled">{{ busy ? '正在提交…' : label }}</UiButton>
  </div>
</template>
