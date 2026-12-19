<script setup lang="ts">
import { useSessionStore } from '../stores/session'
import { computed } from 'vue'
const props=defineProps<{current:string}>()
const session=useSessionStore()
const kinds=computed(()=>session.snapshot?.state.catalogKinds?.filter(kind=>kind==='category'||kind==='tag')||[])
</script>
<template><nav v-if="kinds.length" class="tabbar course-module-tabs" aria-label="课程管理"><RouterLink class="tab" :class="{sel:props.current==='courses'}" :to="{name:'editor'}">课程</RouterLink><RouterLink v-for="kind in kinds" :key="kind" class="tab" :class="{sel:props.current===kind}" :to="{name:'catalog-settings',params:{kind}}">{{kind==='category'?'课程分类':'课程标签'}}</RouterLink></nav></template>
