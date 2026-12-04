<script setup>
import { computed, onUpdated } from "vue";
import { ui } from "../bridge.js";
import CourseCard from "../components/CourseCard.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Tabs from "../components/Tabs.vue";
import { emptyTitle, learningEmptyAction, learningEmptyLabels } from "../domain/copy.js";

const tabs = [
  { value: "进行中", label: "进行中" },
  { value: "已完成", label: "已完成" },
  { value: "必修任务", label: "必修任务" },
];

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const list = z.state.courses.filter(z.visible);
  const groups = {
    进行中: list.filter((course) => z.hasLearningActivity(course) && z.progress(course) < 100),
    已完成: list.filter((course) => z.progress(course) === 100),
    必修任务: list.filter((course) => z.myTask(course)),
  };
  const tab = groups[z.transient.group] ? z.transient.group : "进行中";
  return { tab, groups, options: tabs.map((item) => ({ ...item, label: `${item.label} (${groups[item.value].length})` })) };
});

function select(tab) {
  window.zhixu.transient.group = tab;
  window.__zhixu.touch();
}
function progressOf(course) {
  return window.zhixu.progress(course);
}
function taskLabel(course) {
  return window.zhixu.myTask(course) ? "必修" : "选修";
}
function courseHref(course) {
  return window.zhixu.courseLink(course);
}

onUpdated(() => window.__zhixu.afterPaint());
</script>

<template>
  <PageHeader title="我的学习" description="查看学习进度和必修课程。" />
  <Tabs label="学习分组" :model-value="model.tab" :options="model.options" @update:model-value="select" />
  <div v-if="model.groups[model.tab].length" class="coursegrid catalog-grid">
    <CourseCard
      v-for="course in model.groups[model.tab]"
      :key="course.id"
      :course="course"
      show-progress
      :progress="progressOf(course)"
      :context="taskLabel(course)"
      :href="courseHref(course)"
    />
  </div>
  <EmptyState
    v-else
    level="page"
    :title="emptyTitle(learningEmptyLabels[model.tab])"
    :action="learningEmptyAction(model.tab)"
  />
</template>
