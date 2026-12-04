<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import DataTable from "../components/DataTable.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import { paged, turn } from "../domain/page.js";
import { icon } from "../icons.js";

const columns = [
  { key: "name", label: "部门", minWidth: 160 },
  { key: "accounts", label: "账号", width: 100 },
  { key: "courses", label: "课程", width: 100 },
  { key: "actions", label: "操作", width: 160 },
];

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const courses = new Map();
  const accounts = new Map();
  for (const course of z.state.courses) {
    const draft = z.state.edits[course.id];
    for (const name of new Set([course.dept, draft?.dept].filter(Boolean))) courses.set(name, (courses.get(name) || 0) + 1);
  }
  for (const user of z.state.accounts || []) {
    if (user.status !== "removed") accounts.set(user.dept, (accounts.get(user.dept) || 0) + 1);
  }
  const page = paged("catalog-department", z.depts, 12);
  return {
    page,
    rows: page.items.map((name) => ({ id: name, name, accounts: accounts.get(name) || 0, courses: courses.get(name) || 0 })),
  };
});
</script>

<template>
  <PageHeader title="部门管理" description="部门决定账号归属，以及课程、任务和报表能看到的数据范围。">
    <Button variant="primary" data-act="catalog-add" data-kind="department"><span v-html="icon('plus')" />新增部门</Button>
  </PageHeader>
  <section class="panel pad">
    <div class="sec-title"><h2>部门列表 <span class="count">{{ model.page.total }}</span></h2></div>
    <DataTable v-if="model.rows.length" :columns="columns" :rows="model.rows">
      <template #name="{ row }"><strong>{{ row.name }}</strong></template>
      <template #actions="{ row }">
        <Button data-act="catalog-rename" data-kind="department" :data-name="row.name">改名</Button>
        <Button variant="text" data-act="catalog-delete" data-kind="department" :data-name="row.name">删除</Button>
      </template>
    </DataTable>
    <EmptyState v-else level="page" icon-name="people" title="还没有部门" />
    <Pagination :page="model.page.page" :page-size="12" :total="model.page.total" unit="个" @update:page="turn('catalog-department', $event)" />
  </section>
</template>
