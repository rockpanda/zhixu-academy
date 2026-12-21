<script setup lang="ts">
import { computed,ref,watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSessionStore } from '../stores/session'
import { catalogCounts } from '../domain/courses'
import UiCell from '../components/UiCell.vue'
import PageHeader from '../components/PageHeader.vue'
import CourseModuleTabs from '../components/CourseModuleTabs.vue'
import CatalogEditor from '../components/CatalogEditor.vue'
import UiButton from '../components/UiButton.vue'
import EmptyState from '../components/EmptyState.vue'
import UiPagination from '../components/UiPagination.vue'
import UiBanner from '../components/UiBanner.vue'
const session=useSessionStore(),route=useRoute()
const kinds=computed(()=>session.snapshot?.state.catalogKinds?.filter(kind=>kind==='category'||kind==='tag')||[])
const kind=computed<'category'|'tag'>(()=>route.params.kind==='tag'&&kinds.value.includes('tag')?'tag':kinds.value.includes('category')?'category':'tag')
const label=computed(()=>kind.value==='category'?'课程分类':'课程标签')
const rows=computed(()=>session.snapshot?catalogCounts(session.snapshot.state,kind.value,kind.value==='category'?session.snapshot.subjects:session.snapshot.tags):[])
const page=ref(1),action=ref<'create'|'rename'|'delete'|null>(null),old=ref(''),success=ref('')
watch(kind,()=>{page.value=1;action.value=null;success.value=''})
watch(()=>rows.value.length,total=>{page.value=Math.min(page.value,Math.max(1,Math.ceil(total/12)))})
function open(next:'create'|'rename'|'delete',name=''){old.value=name;action.value=next}
async function saved(){action.value=null;success.value=label.value+'已更新。';await session.load()}
</script>
<template><div class="admin-course-page"><PageHeader title="课程管理" description="分类和标签供课程筛选、编辑使用，课程数包含可见课程及其草稿。"><UiButton primary icon="plus" :disabled="!!session.error" @click="open('create')">新增{{label}}</UiButton></PageHeader><CourseModuleTabs :current="kind" /><UiBanner v-if="success">{{success}}</UiBanner><section class="panel pad accounts-panel"><div class="sec-title"><h2>{{label}} <span class="count">{{rows.length}}</span></h2></div><div v-if="rows.length" class="tablewrap"><table class="mobile-table catalog-table" role="table"><thead><tr><th>名称</th><th>课程</th><th>操作</th></tr></thead><tbody><tr v-for="row in rows.slice((page-1)*12,page*12)" :key="row.name"><UiCell><strong>{{row.name}}</strong></UiCell><UiCell label="课程">{{row.count}}</UiCell><UiCell><div class="table-inline-actions"><UiButton icon="edit" :disabled="!!session.error" @click="open('rename',row.name)">改名</UiButton><UiButton class="btn-danger-ghost" icon="trash" :disabled="!!session.error" @click="open('delete',row.name)">删除</UiButton></div></UiCell></tr></tbody></table></div><EmptyState v-else :message="`暂无${label}。`"/><UiPagination :page="page" :total="rows.length" :page-size="12" @change="page=$event"/></section><CatalogEditor v-if="action" :kind="kind" :action="action" :old="old" @close="action=null" @saved="saved"/></div></template>
