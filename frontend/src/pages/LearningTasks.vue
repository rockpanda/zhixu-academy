<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Tabs from "../components/Tabs.vue";
import { emptyTitle, taskEmptyLabels } from "../domain/copy.js";
import { icon } from "../icons.js";

const options = [
  { value: "待完成", label: "待完成" },
  { value: "已逾期", label: "已逾期" },
  { value: "已完成", label: "已完成" },
];

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const tab = ["待完成", "已逾期", "已完成"].includes(z.transient.task) ? z.transient.task : "待完成";
  const rows = z.mine().filter((task) => tab === "已完成" ? z.taskDone(task) : !z.taskDone(task) && (tab === "已逾期" ? z.days(task) < 0 : z.days(task) >= 0))
    .map((task) => {
      const course = z.course(task.course);
      const done = z.taskDone(task);
      return {
        id: task.id,
        title: course?.title || "课程",
        source: task.source,
        due: task.due,
        progress: course ? z.progress(course) : 0,
        href: course ? z.courseLink(course) : "#/courses",
        action: done ? "复习课程" : "去学习",
        badge: done ? "已完成" : z.remaining(task),
        tone: done ? "success" : z.days(task) <= 2 ? "amber" : "",
        lateNote: z.days(task) < 0 && !task.late && !done,
      };
    });
  return { tab, rows };
});

function select(tab) {
  window.zhixu.transient.task = tab;
  window.__zhixu.touch();
}
</script>

<template>
  <PageHeader title="学习任务" description="按截止时间安排必修课程。" />
  <Tabs label="任务状态" :model-value="model.tab" :options="options" @update:model-value="select" />
  <div class="panel pad">
    <div v-for="row in model.rows" :key="row.id" class="row">
      <span class="badgeicon" v-html="icon('task')" />
      <div class="grow">
        <h3>{{ row.title }} <Badge :text="row.badge" :tone="row.tone" /></h3>
        <p>{{ row.source }} 指派 · {{ row.due }} 截止 · 进度 {{ row.progress }}%</p>
        <p v-if="row.lateNote" class="urgenttxt">仍可学习，本任务已停止计入完成。</p>
      </div>
      <Button variant="text" :href="row.href">{{ row.action }}</Button>
    </div>
    <EmptyState v-if="!model.rows.length" level="page" icon-name="task" :title="emptyTitle(taskEmptyLabels[model.tab])" />
  </div>
</template>
