<script setup lang="ts">
import { ref,onMounted,onBeforeUnmount } from 'vue'
import UiIcon from './UiIcon.vue'
defineProps<{ title: string; count?: number }>()
const details=ref<HTMLDetailsElement>()
function outside(event:MouseEvent){if(details.value?.open&&event.target instanceof Node&&!details.value.contains(event.target))details.value.open=false}
function escape(event:KeyboardEvent){if(event.key==='Escape'&&details.value?.open){event.preventDefault();details.value.open=false;details.value.querySelector('summary')?.focus()}}
onMounted(()=>{document.addEventListener('click',outside);document.addEventListener('keydown',escape)})
onBeforeUnmount(()=>{document.removeEventListener('click',outside);document.removeEventListener('keydown',escape)})
</script>
<template><details ref="details" class="ui-disclosure"><summary class="catalog-filter-trigger"><span>{{title}}<span v-if="count" class="count">{{count}}</span></span><UiIcon name="down" /></summary><slot /></details></template>
