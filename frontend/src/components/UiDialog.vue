<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import UiIcon from './UiIcon.vue'
const props = defineProps<{ title: string; busy?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement>()
let previous: HTMLElement | null = null
onMounted(() => { previous = document.activeElement as HTMLElement; dialog.value?.showModal() })
onBeforeUnmount(() => { dialog.value?.close(); previous?.focus() })
function cancel(event: Event) { event.preventDefault(); if (!props.busy) emit('close') }
</script>
<template>
  <Teleport to="body">
    <dialog id="dialog" ref="dialog" aria-labelledby="vue-dialog-heading" @cancel="cancel">
      <div class="dialogtitle"><h2 id="vue-dialog-heading">{{ title }}</h2><button type="button" class="iconbtn" aria-label="关闭" :disabled="busy" @click="emit('close')"><UiIcon name="x" /></button></div>
      <div class="dialogbody"><slot /></div>
    </dialog>
  </Teleport>
</template>
