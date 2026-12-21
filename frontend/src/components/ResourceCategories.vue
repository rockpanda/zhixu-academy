<script setup lang="ts">
import {ref} from 'vue'
import {academyApi} from '../api/client'
import type {ResourceCatalog} from '../api/types'
import UiDialog from './UiDialog.vue'
import UiDialogFooter from './UiDialogFooter.vue'
import UiButton from './UiButton.vue'
import UiField from './UiField.vue'
import UiBanner from './UiBanner.vue'
import EmptyState from './EmptyState.vue'
const props=defineProps<{catalog:ResourceCatalog}>()
const emit=defineEmits<{close:[];updated:[]}>()
const action=ref<'create'|'rename'|'delete'>('create'),target=ref<{id:string;name:string}|null>(null),name=ref(''),busy=ref(false),error=ref('')
function choose(kind:'create'|'rename'|'delete',item:{id:string;name:string}|null=null){action.value=kind;target.value=item;name.value=item?.name||'';error.value=''}
async function save(){
 if(busy.value||!props.catalog.canManage)return
 busy.value=true;error.value=''
 try{await academyApi.saveLibraryCategory({action:action.value,...(target.value?{id:target.value.id}:{}),...(action.value!=='delete'?{name:name.value}:{})});choose('create');emit('updated')}
 catch(reason){error.value=(reason as Error).message}finally{busy.value=false}
}
</script>
<template><UiDialog title="管理分类" :busy="busy" @close="emit('close')"><template v-if="action==='create'"><div v-for="item in catalog.categories" :key="item.id" class="row resource-category-row"><div class="grow"><b>{{item.name}}</b></div><div class="actions"><UiButton icon="edit" :disabled="busy" @click="choose('rename',item)">改名</UiButton><UiButton icon="trash" class="btn-danger-ghost" :disabled="busy" @click="choose('delete',item)">删除</UiButton></div></div><EmptyState v-if="!catalog.categories.length" message="还没有分类。"/></template><form @submit.prevent="save"><div v-if="action==='delete'" class="confirmation-impact"><strong>{{target?.name}}</strong><p>分类删除后，其中的文件会变为未分类。文件本身不会删除。</p></div><UiField v-else :label="action==='create'?'新分类':'分类名称'"><input v-model="name" maxlength="20" required/></UiField><UiBanner v-if="error" tone="danger">{{error}}</UiBanner><UiDialogFooter :label="action==='create'?'添加分类':action==='delete'?'确认删除':'保存'" :busy="busy" :danger="action==='delete'" @cancel="action==='create'?emit('close'):choose('create')"/></form></UiDialog></template>
