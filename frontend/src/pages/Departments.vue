<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { departmentRows } from '../domain/organization'
import { useSessionStore } from '../stores/session'
import UiCell from '../components/UiCell.vue'
import PageHeader from '../components/PageHeader.vue'
import UiButton from '../components/UiButton.vue'
import CatalogEditor from '../components/CatalogEditor.vue'
import UiBanner from '../components/UiBanner.vue'
import UiPagination from '../components/UiPagination.vue'
import EmptyState from '../components/EmptyState.vue'

const session = useSessionStore()
const rows = computed(() => session.snapshot ? departmentRows(session.snapshot.depts, session.snapshot.state) : [])
const page = ref(1)
const pageRows = computed(() => rows.value.slice((page.value - 1) * 12, page.value * 12))
watch(() => rows.value.length, total => { page.value = Math.min(page.value, Math.max(1, Math.ceil(total / 12))) })
const action = ref<'create' | 'rename' | 'delete' | null>(null)
const old = ref('')
const success = ref('')
function open(kind: 'create' | 'rename' | 'delete', target = '') { old.value=target; action.value=kind }
async function saved(){action.value=null;success.value='部门已更新。';await session.load()}
</script>
<template>
  <PageHeader title="部门管理" description="部门决定账号归属，以及课程、任务和报表能看到的数据范围。"><UiButton primary icon="plus" :disabled="!!session.error" @click="open('create')">新增部门</UiButton></PageHeader>
  <UiBanner v-if="success">{{ success }}</UiBanner>
  <section class="panel pad accounts-panel">
    <div class="sec-title"><h2>部门列表 <span class="count">{{ rows.length }}</span></h2></div>
    <div v-if="rows.length" class="tablewrap"><table class="mobile-table catalog-table" role="table"><thead><tr><th>部门</th><th>账号</th><th>课程</th><th>操作</th></tr></thead><tbody>
      <tr v-for="row in pageRows" :key="row.name"><UiCell><strong>{{ row.name }}</strong></UiCell><UiCell label="账号">{{ row.accounts }}</UiCell><UiCell label="课程">{{ row.courses }}</UiCell><UiCell><div class="table-inline-actions"><UiButton icon="edit" :disabled="!!session.error" @click="open('rename', row.name)">改名</UiButton><UiButton class="btn-danger-ghost" icon="trash" :disabled="!!session.error" @click="open('delete', row.name)">删除</UiButton></div></UiCell></tr>
    </tbody></table></div>
    <EmptyState v-else message="暂无部门。" />
    <UiPagination :page="page" :total="rows.length" :page-size="12" @change="page = $event" />
  </section>
  <CatalogEditor v-if="action" kind="department" :action="action" :old="old" @close="action=null" @saved="saved" />
</template>
