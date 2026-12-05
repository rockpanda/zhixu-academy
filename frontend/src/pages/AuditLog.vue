<script setup>
import { onMounted, ref } from "vue";
import DataTable from "../components/DataTable.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";

const columns = [
  { key: "time", label: "时间", minWidth: 180 },
  { key: "actor", label: "操作者", width: 140 },
  { key: "action", label: "操作", width: 160 },
  { key: "object", label: "对象", minWidth: 160 },
];

const rows = ref([]);
const page = ref(1);
const total = ref(0);
const pageSize = ref(20);
const error = ref("");
const loading = ref(true);

async function load(next = page.value) {
  loading.value = true;
  try {
    const result = await window.requestJson(`/api/audit?page=${next}`);
    rows.value = (result.items || []).map((item) => ({
      id: `${item.created}-${item.actor}-${item.action}-${item.object}`,
      time: new Date(item.created).toLocaleString("zh-CN"),
      actor: item.actor,
      action: item.action,
      object: item.object,
    }));
    page.value = result.page;
    total.value = result.total;
    pageSize.value = result.pageSize || 20;
    error.value = "";
  } catch (reason) {
    error.value = reason.message;
  } finally {
    loading.value = false;
  }
}

onMounted(() => load(1));
</script>

<template>
  <PageHeader title="操作日志" description="查看账号、课程和设置的变更记录。" />
  <section class="panel pad">
    <div class="sec-title"><h2>操作记录</h2></div>
    <p v-if="loading && !rows.length" class="footnote">正在加载…</p>
    <p v-else-if="error && !rows.length" class="error" role="alert">{{ error }}</p>
    <EmptyState v-else-if="!rows.length" level="page" icon-name="clock" title="还没有操作记录" />
    <template v-else>
      <DataTable :columns="columns" :rows="rows" />
      <Pagination :page="page" :page-size="pageSize" :total="total" unit="条" label="日志分页" @update:page="load" />
    </template>
  </section>
</template>
