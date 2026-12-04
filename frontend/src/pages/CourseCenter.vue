<script setup>
import { computed, onUpdated, ref, watch } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import CourseCard from "../components/CourseCard.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import SearchField from "../components/SearchField.vue";
import Tabs from "../components/Tabs.vue";

const draftQuery = ref("");
watch(() => ui.tick, () => {
  if (document.activeElement?.closest?.(".catalog-search")) return;
  draftQuery.value = window.zhixu.transient.q || "";
}, { immediate: true });

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const filters = z.transient;
  const all = z.state.courses.filter(z.visible);
  const popularity = (course) => z.state.courseStats?.[course.id]?.started ?? z.people.filter((person) => z.learnt(course, person[0])).length;
  const rate = (course) => (z.state.courseStats?.[course.id]?.finished ?? z.people.filter((person) => z.progress(course, person[0]) === 100).length) / Math.max(1, popularity(course));
  const courses = all.filter((course) =>
    (!filters.q || [course.title, course.author, course.category, ...(course.tags || [])].some((value) => String(value).toLowerCase().includes(filters.q.toLowerCase())))
    && (!filters.cat || course.category === filters.cat)
    && (!filters.tag || course.tags?.includes(filters.tag))
    && (!filters.dept || course.dept === filters.dept)
    && (!filters.required || (z.myTask(course) ? "必修" : "选修") === filters.required)
    && (!filters.st || filters.st === (z.progress(course) === 100 ? "已完成" : z.learnt(course) ? "进行中" : "未开始")));
  courses.sort((a, b) => filters.sort === "最热学习" ? popularity(b) - popularity(a) : filters.sort === "完成率" ? rate(b) - rate(a) : b.date.localeCompare(a.date));
  const advanced = ["tag", "required", "st", "dept"].filter((key) => filters[key]).length;
  return { courses, filters, advanced, subjects: z.subjects, depts: z.depts, tags: z.tags };
});

const categories = computed(() => [{ value: "", label: "全部" }, ...model.value.subjects.map((subject) => ({ value: subject, label: subject }))]);
const showReset = computed(() => Boolean(model.value.filters.cat || model.value.filters.q || model.value.filters.tag || model.value.filters.required || model.value.filters.st || model.value.filters.dept || model.value.filters.sort !== "最新发布"));

function patch(values) {
  Object.assign(window.zhixu.transient, values);
  window.__zhixu.touch();
}
function search(query) {
  patch({ q: query.trim() });
}
function reset() {
  draftQuery.value = "";
  patch({ q: "", cat: "", tag: "", st: "", dept: "", required: "", sort: "最新发布" });
}
function taskLabel(course) {
  return window.zhixu.myTask(course) ? "必修" : "选修";
}
function courseHref(course) {
  return window.zhixu.courseLink(course);
}
function filterIcon() {
  return window.zhixu.ic("filter");
}

onUpdated(() => window.__zhixu.afterPaint());
</script>

<template>
  <PageHeader title="课程中心" description="浏览公司课程，按岗位需要选择视频和课件。" />
  <div class="sec-title catalog-list-head">
    <h2>全部课程 <span class="count">{{ model.courses.length }}</span></h2>
    <div class="filterbar catalog-toolbar" aria-label="课程筛选">
      <Tabs kind="pill" label="课程分类快捷筛选" :model-value="model.filters.cat" :options="categories" @update:model-value="patch({ cat: $event })" />
      <div class="catalog-toolbar-controls">
        <details class="catalog-filter-menu">
          <summary class="catalog-filter-trigger" :data-active="Boolean(model.advanced)">
            <span v-html="filterIcon()" />筛选
            <span v-if="model.advanced" class="catalog-filter-count">{{ model.advanced }}</span>
          </summary>
          <div class="catalog-filter-fields">
            <label class="catalog-filter-field"><span>学习性质</span>
              <select class="zx-native" :value="model.filters.required" @change="patch({ required: $event.target.value })">
                <option value="">全部</option><option>必修</option><option>选修</option>
              </select>
            </label>
            <label class="catalog-filter-field"><span>学习状态</span>
              <select :value="model.filters.st" @change="patch({ st: $event.target.value })">
                <option value="">全部</option><option>未开始</option><option>进行中</option><option>已完成</option>
              </select>
            </label>
            <label class="catalog-filter-field"><span>发布部门</span>
              <select :value="model.filters.dept" @change="patch({ dept: $event.target.value })">
                <option value="">全部</option><option v-for="dept in model.depts" :key="dept">{{ dept }}</option>
              </select>
            </label>
            <label v-if="model.tags.length" class="catalog-filter-field"><span>课程标签</span>
              <select :value="model.filters.tag" @change="patch({ tag: $event.target.value })">
                <option value="">全部</option><option v-for="tag in model.tags" :key="tag">{{ tag }}</option>
              </select>
            </label>
          </div>
        </details>
        <div class="course-sort">
          <select aria-label="课程排序" :value="model.filters.sort" @change="patch({ sort: $event.target.value })">
            <option>最新发布</option><option>最热学习</option><option>完成率</option>
          </select>
        </div>
        <Button v-if="showReset" variant="text" @click="reset">重置</Button>
        <SearchField :model-value="draftQuery" label="搜索课程名称或讲师" placeholder="搜索课程或讲师" @update:model-value="draftQuery = $event" @search="search" />
      </div>
    </div>
  </div>
  <div v-if="model.courses.length" class="coursegrid catalog-grid">
    <CourseCard
      v-for="course in model.courses"
      :key="course.id"
      :course="course"
      :context="taskLabel(course)"
      :href="courseHref(course)"
    />
  </div>
  <EmptyState v-else level="page" title="没有找到符合条件的课程。" :action="{ label: '清除筛选', onClick: reset }" />
</template>
