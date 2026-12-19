<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { academyApi } from '../api/client'
import type { CatalogKind, CatalogReference } from '../api/types'
import UiDialog from './UiDialog.vue'
import UiDialogFooter from './UiDialogFooter.vue'
import UiField from './UiField.vue'
import UiBanner from './UiBanner.vue'
const props=defineProps<{kind:CatalogKind; action:'create'|'rename'|'delete'; old:string}>()
const emit=defineEmits<{close:[];saved:[]}>()
const name=ref(props.old), references=ref<CatalogReference[]>([]), checking=ref(false), ready=ref(false), busy=ref(false), error=ref('')
const label=computed(()=>({department:'部门',category:'课程分类',tag:'课程标签'})[props.kind])
const title=computed(()=>({create:'新增',rename:'改名',delete:'删除'})[props.action]+label.value)
const controller=new AbortController()
onMounted(async()=>{
  if(props.action!=='delete')return
  checking.value=true
  try{references.value=await academyApi.catalogReferences(props.kind,props.old,controller.signal);ready.value=true}
  catch(reason){if(!controller.signal.aborted)error.value=(reason as Error).message}
  finally{checking.value=false}
})
onBeforeUnmount(()=>controller.abort())
async function submit(){
  if(busy.value || (props.action==='delete'&&(!ready.value||references.value.length)))return
  busy.value=true;error.value=''
  try{await academyApi.saveCatalog(props.kind,props.action,props.old,name.value);emit('saved')}
  catch(reason){error.value=(reason as Error).message}
  finally{busy.value=false}
}
</script>
<template><UiDialog :title="title" :busy="busy" @close="emit('close')"><form class="platform-form" data-operation="catalog" @submit.prevent="submit">
  <template v-if="action==='delete'"><div class="confirmation-impact"><strong>{{old}}</strong><p>{{checking?'正在检查引用…':references.length?'删除前需要先处理下面这些引用。':'删除后将从相应的筛选和编辑选项中移除。'}}</p></div><ul v-if="references.length" class="reference-list"><li v-for="(item,index) in references.slice(0,12)" :key="index"><strong>{{item.label}}</strong><span class="chip" :class="item.detail==='回收站'?'amber':item.detail==='已发布'?'success':'neutral'">{{item.detail}}</span></li><li v-if="references.length>12" class="reference-more">另有 {{references.length-12}} 项</li></ul></template>
  <UiField v-else label="名称"><input v-model="name" maxlength="40" required autofocus /></UiField><UiBanner v-if="error" tone="danger">{{error}}</UiBanner><UiDialogFooter :label="action==='delete'?'确认删除':'保存'" :busy="busy" :danger="action==='delete'" :disabled="action==='delete'&&(!ready||references.length>0)" @cancel="emit('close')" />
</form></UiDialog></template>
