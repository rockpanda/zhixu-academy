<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { academyApi } from '../api/client'
import type { AuditEvent, Page } from '../api/types'
import PageHeader from '../components/PageHeader.vue'
import EmptyState from '../components/EmptyState.vue'
import UiButton from '../components/UiButton.vue'
import UiBanner from '../components/UiBanner.vue'
import UiPagination from '../components/UiPagination.vue'
import UiDataTable from '../components/UiDataTable.vue'

const result = ref<Page<AuditEvent> | null>(null)
const loading = ref(false)
const error = ref('')
let controller: AbortController | undefined
let requestedPage = 1

async function load(page = requestedPage) {
  controller?.abort()
  const request = new AbortController()
  controller = request
  requestedPage = page
  loading.value = true
  error.value = ''
  try {
    const data = await academyApi.audit(page, request.signal)
    if (controller === request) result.value = data
  } catch (reason) {
    if (!request.signal.aborted) error.value = reason instanceof Error ? reason.message : '加载失败。'
  } finally {
    if (controller === request) loading.value = false
  }
}

onMounted(() => load())
onBeforeUnmount(() => controller?.abort())
</script>

<template>
  <PageHeader title="操作日志" description="查看账号、课程和设置的变更记录。" />
  <section class="panel pad" :aria-busy="loading">
    <div class="sec-title"><h2>操作记录 <span v-if="result" class="count">{{ result.total }}</span></h2></div>
    <UiBanner v-if="error" tone="danger">
      {{ error }} <UiButton :disabled="loading" @click="load()">重试</UiButton>
    </UiBanner>
    <p v-if="loading" role="status" class="footnote">正在加载…</p>
    <template v-if="result">
      <UiDataTable v-if="result.items.length" :headers="['时间', '操作者', '操作', '对象']"
        :rows="result.items.map(row => ({ key: row.id, cells: [new Date(row.created).toLocaleString('zh-CN'), row.actor, row.action, row.object] }))" />
      <EmptyState v-else message="暂无操作记录。" />
      <UiPagination :page="result.page" :total="result.total" :page-size="result.pageSize" :disabled="loading" @change="load" />
    </template>
  </section>
</template>
