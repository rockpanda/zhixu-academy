<script setup lang="ts">
import { computed,onMounted,onBeforeUnmount,ref } from 'vue'
import { academyApi } from '../api/client'
import { resourceLabel } from '../domain/resources'
import type {ResourceItem,Chapter} from '../api/types'
import {chapterFromResource} from '../domain/editor'
import UiDialog from './UiDialog.vue'
import UiDialogFooter from './UiDialogFooter.vue'
import UiSearch from './UiSearch.vue'
import UiCheck from './UiCheck.vue'
import UiBanner from './UiBanner.vue'
import EmptyState from './EmptyState.vue'
const props=defineProps<{single?:boolean}>()
const emit=defineEmits<{close:[];selected:[chapters:Chapter[]]}>()
const items=ref<ResourceItem[]>([]),selected=ref<string[]>([]),query=ref(''),loading=ref(true),busy=ref(false),error=ref('')
const controller=new AbortController()
const rows=computed(()=>items.value.filter(item=>item.attachable&&item.storage!=='failed'&&['video/','application/'].some(prefix=>item.mime.startsWith(prefix))&&item.filename.toLowerCase().includes(query.value.trim().toLowerCase())))
onMounted(async()=>{try{items.value=await academyApi.library(controller.signal)}catch(reason){if(!controller.signal.aborted)error.value=(reason as Error).message}finally{loading.value=false}})
onBeforeUnmount(()=>controller.abort())
function toggle(id:string,value:boolean){selected.value=value?(props.single?[id]:[...new Set([...selected.value,id])]):selected.value.filter(item=>item!==id)}
async function submit(){if(!selected.value.length||busy.value)return;busy.value=true;error.value='';try{const chapters:Chapter[]=[];for(const id of selected.value){const item=items.value.find(item=>item.id===id);if(!item)continue;chapters.push(chapterFromResource(await academyApi.resource(id,controller.signal),id,item.filename))}emit('selected',chapters)}catch(reason){if(!controller.signal.aborted)error.value=(reason as Error).message}finally{busy.value=false}}
</script>
<template><UiDialog :title="single?'替换章节资源':'从资源库添加章节'" :busy="busy" @close="emit('close')"><form @submit.prevent="submit"><UiSearch v-model="query" label="搜索资源"/><p v-if="loading" class="footnote">正在加载…</p><div v-else class="library-pick-list ui-surface"><UiCheck v-for="item in rows" :key="item.id" :model-value="selected.includes(item.id)" :label="item.filename" :detail="resourceLabel(item)" permission :disabled="busy" @update:model-value="toggle(item.id,$event)"/><EmptyState v-if="!rows.length" message="没有符合条件的可用资源。"/></div><p v-if="selected.length" class="footnote">已选择 {{selected.length}} 个资源。转换未完成的课件可以先保存为草稿。</p><UiBanner v-if="error" tone="danger">{{error}}</UiBanner><UiDialogFooter label="确认" :busy="busy" :disabled="loading||!selected.length" @cancel="emit('close')"/></form></UiDialog></template>
