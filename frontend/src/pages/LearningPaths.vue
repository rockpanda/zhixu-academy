<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import DataTable from "../components/DataTable.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import PathStepper from "../components/PathStepper.vue";
import { paged, turn } from "../domain/page.js";
import { icon } from "../icons.js";

const manage = computed(() => ui.route === "path-admin");

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const items = manage.value ? (z.state.managedPaths || []) : (z.state.paths || []);
  const current = ui.id && ui.id !== "list" ? items.find((item) => item.id === ui.id) : null;
  if (current) {
    const courses = (current.courseIds || []).map((id) => z.course(id)).filter(Boolean);
    return {
      detail: true,
      item: current,
      courses: courses.map((course, index) => ({
        id: course.id,
        title: course.title,
        href: z.courseLink(course),
        progress: z.progress(course),
        index,
      })),
      done: courses.filter((course) => z.progress(course) === 100).length,
      total: courses.length,
    };
  }
  const page = paged("paths", items, 10);
  return {
    detail: false,
    page,
    rows: page.items.map((item) => ({
      id: item.id,
      title: item.title,
      audience: item.audience,
      count: (item.courseIds || []).length,
      published: item.published,
      href: z.href(manage.value ? "path-admin" : "paths", item.id),
    })),
    cards: items.map((item) => {
      const courses = (item.courseIds || []).map((id) => z.course(id)).filter(Boolean);
      const done = courses.filter((course) => z.progress(course) === 100).length;
      return { id: item.id, title: item.title, done, total: courses.length, href: z.href("paths", item.id) };
    }),
  };
});

const columns = [
  { key: "title", label: "名称", minWidth: 180 },
  { key: "audience", label: "可见范围", width: 140 },
  { key: "count", label: "课程数", width: 100 },
  { key: "published", label: "状态", width: 120 },
  { key: "actions", label: "操作", width: 220 },
];
const back = computed(() => (manage.value ? "#/path-admin" : "#/paths"));
</script>

<template>
  <template v-if="model.detail">
    <PageHeader :title="model.item.title" :description="model.item.intro || '按顺序完成路径中的课程。'">
      <Button variant="text" :href="back"><span v-html="icon('back')" />返回</Button>
    </PageHeader>
    <section class="panel pad">
      <p class="meta">{{ manage ? `${model.item.audience} · ` : "" }}{{ model.done }} / {{ model.total }} 门已完成</p>
      <PathStepper v-if="model.courses.length" :steps="model.courses.map((course) => course.title)" :current="model.courses.findIndex((course) => course.progress < 100)" label="路径课程" />
      <a v-for="course in model.courses" :key="course.id" class="row" :href="course.href">
        <span class="tileicon" v-html="icon('book')" />
        <div class="grow"><b>{{ course.index + 1 }}. {{ course.title }}</b><p>{{ course.progress }}%</p></div>
        <Badge :text="course.progress === 100 ? '已完成' : '未完成'" :tone="course.progress === 100 ? 'success' : 'neutral'" />
      </a>
      <EmptyState v-if="!model.courses.length" level="module" title="路径中还没有可用课程。" icon-name="" />
    </section>
  </template>
  <template v-else-if="manage">
    <PageHeader title="学习路径" description="按岗位或主题串联多门课程。">
      <Button variant="primary" data-act="path-edit"><span v-html="icon('plus')" />新建路径</Button>
    </PageHeader>
    <section class="panel pad">
      <DataTable v-if="model.rows.length" :columns="columns" :rows="model.rows">
        <template #title="{ row }"><a :href="row.href"><strong>{{ row.title }}</strong></a></template>
        <template #count="{ row }">{{ row.count }} 门</template>
        <template #published="{ row }"><Badge :text="row.published ? '已发布' : '草稿'" :tone="row.published ? 'success' : 'neutral'" /></template>
        <template #actions="{ row }">
          <Button data-act="path-edit" :data-id="row.id">编辑</Button>
          <Button variant="text" data-act="path-publish" :data-id="row.id">{{ row.published ? "取消发布" : "发布" }}</Button>
          <Button variant="text" data-act="path-remove" :data-id="row.id">删除</Button>
        </template>
      </DataTable>
      <EmptyState v-else level="page" icon-name="layers" title="还没有学习路径" />
      <Pagination :page="model.page.page" :page-size="10" :total="model.page.total" unit="条" @update:page="turn('paths', $event)" />
    </section>
  </template>
  <template v-else>
    <PageHeader title="学习路径" description="按岗位或主题串联多门课程。" />
    <section class="panel pad">
      <a v-for="item in model.cards" :key="item.id" class="row" :href="item.href">
        <span class="tileicon" v-html="icon('layers')" />
        <div class="grow"><b>{{ item.title }}</b><p>{{ item.done }} / {{ item.total }} 门已完成</p></div>
        <Badge :text="item.total && item.done === item.total ? '已完成' : '去学习'" :tone="item.total && item.done === item.total ? 'success' : 'neutral'" />
      </a>
      <EmptyState v-if="!model.cards.length" level="page" icon-name="layers" title="还没有学习路径" />
    </section>
  </template>
</template>
