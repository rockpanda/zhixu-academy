<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import DataTable from "../components/DataTable.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import Tabs from "../components/Tabs.vue";
import { paged, turn } from "../domain/page.js";
import { icon } from "../icons.js";

const labels = { category: "课程分类", tag: "课程标签" };

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const kinds = window.zhixu.courseCatalogKinds();
  const kind = kinds.includes(ui.id) ? ui.id : kinds[0];
  if (!kind) return { empty: true };
  const items = kind === "category" ? z.subjects : z.tags;
  const courses = new Map();
  const values = (course) => (kind === "category" ? [course.category] : (course.tags || []));
  for (const course of z.state.courses) {
    const draft = z.state.edits[course.id];
    for (const name of new Set([...values(course), ...(draft ? values(draft) : [])])) courses.set(name, (courses.get(name) || 0) + 1);
  }
  const page = paged(`catalog-${kind}`, items, 12);
  return {
    kind,
    label: labels[kind],
    kinds: kinds.map((item) => ({ value: item, label: labels[item] || item })),
    page,
    rows: page.items.map((name) => ({ id: name, name, count: courses.get(name) || 0 })),
  };
});

const columns = [
  { key: "name", label: "名称", minWidth: 180 },
  { key: "count", label: "课程", width: 100 },
  { key: "actions", label: "操作", width: 160 },
];

function openKind(kind) {
  location.hash = kind === "courses" ? "#/editor" : window.zhixu.href("catalog-settings", kind);
}
</script>

<template>
  <EmptyState v-if="model.empty" level="page" title="当前账号不能维护课程分类或标签。" />
  <template v-else>
    <div class="admin-course-page">
      <PageHeader title="课程管理" description="分类和标签供课程筛选、编辑使用，课程数包含可见课程及其草稿。">
        <Button variant="primary" data-act="catalog-add" :data-kind="model.kind"><span v-html="icon('plus')" />新增{{ model.label }}</Button>
      </PageHeader>
      <Tabs label="课程管理" :model-value="model.kind" :options="[{ value: 'courses', label: '课程' }, ...model.kinds]" @update:model-value="openKind" />
      <section class="panel pad">
        <div class="sec-title"><h2>{{ model.label }} <span class="count">{{ model.page.total }}</span></h2></div>
        <DataTable v-if="model.rows.length" :columns="columns" :rows="model.rows">
          <template #name="{ row }"><strong>{{ row.name }}</strong></template>
          <template #actions="{ row }">
            <Button data-act="catalog-rename" :data-kind="model.kind" :data-name="row.name">改名</Button>
            <Button variant="text" data-act="catalog-delete" :data-kind="model.kind" :data-name="row.name">删除</Button>
          </template>
        </DataTable>
        <EmptyState v-else level="page" :title="`还没有${model.label}`" />
        <Pagination :page="model.page.page" :page-size="12" :total="model.page.total" unit="项" @update:page="turn(`catalog-${model.kind}`, $event)" />
      </section>
    </div>
  </template>
</template>
