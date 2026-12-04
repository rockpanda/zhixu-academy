<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import DataTable from "../components/DataTable.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import { paged, turn } from "../domain/page.js";
import { icon } from "../icons.js";

const columns = [
  { key: "title", label: "标题", minWidth: 180 },
  { key: "audience", label: "受众", width: 120 },
  { key: "status", label: "状态", width: 160 },
  { key: "updated", label: "更新时间", width: 160 },
  { key: "actions", label: "操作", width: 160 },
];

const model = computed(() => {
  ui.tick;
  const items = window.zhixu.state.announcements || [];
  const page = paged("announcements", items, 12);
  return { page, rows: page.items };
});
</script>

<template>
  <PageHeader title="运营管理" description="向学员发布公告。">
    <Button variant="primary" data-act="bulletin-new"><span v-html="icon('plus')" />新建公告</Button>
  </PageHeader>
  <section class="panel pad">
    <div class="sec-title"><h2>公告</h2></div>
    <DataTable v-if="model.rows.length" :columns="columns" :rows="model.rows">
      <template #title="{ row }"><strong>{{ row.title }}</strong></template>
      <template #status="{ row }">
        <Badge :text="row.published ? '已发布' : '草稿'" :tone="row.published ? 'success' : 'neutral'" />
        <Badge v-if="row.pinned" text="置顶" />
      </template>
      <template #actions="{ row }">
        <Button data-act="bulletin-edit" :data-id="row.id">编辑</Button>
        <Button variant="text" data-act="bulletin-remove" :data-id="row.id">删除</Button>
      </template>
    </DataTable>
    <EmptyState v-else level="page" icon-name="notice" title="还没有公告" />
    <Pagination :page="model.page.page" :page-size="12" :total="model.page.total" unit="条" @update:page="turn('announcements', $event)" />
  </section>
</template>
