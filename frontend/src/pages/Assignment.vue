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
  { key: "title", label: "必修课程", minWidth: 180 },
  { key: "due", label: "截止日期", width: 140 },
  { key: "progress", label: "完成 / 指派", width: 140 },
  { key: "source", label: "任务来源", width: 140 },
  { key: "actions", label: "操作", width: 140 },
];

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const list = z.scopedTasks();
  const page = paged("assignments", list, 12);
  return {
    total: list.length,
    page,
    rows: page.items.map((task) => ({
      id: task.id,
      title: z.course(task.course)?.title || "课程",
      due: task.due,
      progress: `${task.people.filter((person) => z.taskDone(task, person)).length} / ${task.people.length}`,
      source: task.source,
    })),
  };
});
</script>

<template>
  <PageHeader title="任务管理" description="按部门或人员分配必修课程，跟踪完成情况。">
    <Button variant="primary" data-act="assign-new"><span v-html="icon('plus')" />指派任务</Button>
  </PageHeader>
  <section class="panel pad">
    <div class="sec-title"><h2>已指派任务 <span class="count">{{ model.total }}</span></h2></div>
    <DataTable v-if="model.rows.length" :columns="columns" :rows="model.rows" empty="还没有已指派的任务">
      <template #title="{ row }"><strong>{{ row.title }}</strong></template>
      <template #actions="{ row }">
        <Button data-act="track" :data-id="row.id"><span v-html="icon('chart')" />跟踪与催办</Button>
      </template>
    </DataTable>
    <EmptyState v-else level="page" icon-name="task" title="还没有已指派的任务" />
    <Pagination :page="model.page.page" :page-size="12" :total="model.page.total" unit="条" label="任务分页" @update:page="turn('assignments', $event)" />
  </section>
</template>
