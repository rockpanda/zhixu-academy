<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import DataTable from "../components/DataTable.vue";
import DateRangePicker from "../components/DateRangePicker.vue";
import EmptyState from "../components/EmptyState.vue";
import FilterBar from "../components/FilterBar.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import ProgressBar from "../components/ProgressBar.vue";
import StatCard from "../components/StatCard.vue";
import Tabs from "../components/Tabs.vue";
import { icon } from "../icons.js";

const reportTabs = ["部门汇总", "课程明细", "人员明细", "章节明细"].map((tab) => ({ value: tab, label: tab }));

function pageOf(key, rows, pageSize) {
  const pages = Math.max(1, Math.ceil(rows.length / pageSize) || 1);
  const page = Math.min(window.zhixu.listPages.get(key) || 1, pages);
  window.zhixu.listPages.set(key, page);
  const start = (page - 1) * pageSize;
  return { page, pageSize, total: rows.length, items: rows.slice(start, start + pageSize) };
}

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  if (!z.canReport()) return { allowed: false };
  const data = z.reportData();
  const report = z.reportRows(data);
  const detail = pageOf("report", report.rows, 10);
  const departments = [...new Set(data.ps.map((person) => person[2]))].map((dept) => {
    const assigned = data.pairs.filter((pair) => pair.p[2] === dept);
    const completed = assigned.filter((pair) => pair.done).length;
    return { dept, assigned: assigned.length, completed, rate: z.percent(completed, assigned.length), width: assigned.length ? 100 * completed / assigned.length : 0 };
  });
  const deptPage = pageOf("report-depts", departments, 8);
  const tasks = data.pairs;
  const minutes = Math.round(data.items.reduce((sum, item) => sum + item.sec, 0) / 6) / 10;
  const courses = z.reportable ? null : null;
    const courseOptions = z.reportable();
    const courseIds = new Set(courseOptions.map((course) => course.id));
    const personIds = new Set(data.ps.map((person) => person[0]));
    const taskOptions = z.state.tasks.filter((task) => courseIds.has(task.course) && (!z.transient.reportCourse || task.course === z.transient.reportCourse) && task.people.some((id) => personIds.has(id)));
    const deptOptions = z.depts.filter((dept) => z.dataScope() !== "department" || z.leadDepts().includes(dept));
    return {
    allowed: true,
    stats: [
      ["学习人数", new Set(data.items.filter((item) => item.started).map((item) => item.p[0])).size],
      ["必修完成率", z.percent(tasks.filter((task) => task.done).length, tasks.length)],
      ["已完成课程人次", data.items.filter((item) => item.pct === 100).length],
      ["累计学习分钟", minutes],
    ],
    departments: deptPage,
    columns: report.heads.map((label, index) => ({ key: `c${index}`, label, minWidth: 96 })),
    rows: detail.items.map((row, index) => Object.fromEntries(row.map((value, cell) => [`c${cell}`, value]))).map((row, index) => ({ ...row, id: `${detail.page}-${index}` })),
    detail,
    tab: z.transient.report || "部门汇总",
    filters: z.transient,
    deptOptions,
    courseOptions,
    taskOptions,
  };
});

function resetPages() {
  window.zhixu.listPages.delete("report");
  window.zhixu.listPages.delete("report-depts");
}
function setFilter(key, value) {
  resetPages();
  window.zhixu.transient[key] = value;
  if (key === "reportDept" || key === "reportCourse") window.zhixu.transient.reportTask = "";
  window.__zhixu.touch();
}
function setRange({ from, to }) {
  resetPages();
  Object.assign(window.zhixu.transient, { reportFrom: from, reportTo: to });
  window.__zhixu.touch();
}
function reset() {
  resetPages();
  Object.assign(window.zhixu.transient, { reportDept: "", reportCourse: "", reportTask: "", reportFrom: "", reportTo: "" });
  window.__zhixu.touch();
}
function selectTab(tab) {
  resetPages();
  window.zhixu.transient.report = tab;
  window.__zhixu.touch();
}
function setPage(key, page) {
  window.zhixu.listPages.set(key, page);
  window.__zhixu.touch();
}
function taskLabel(task) {
  return `${window.zhixu.course(task.course)?.title || "课程"} · ${task.due}`;
}
</script>

<template>
  <PageHeader title="学习报表" description="汇总当前可见范围内的学习记录和任务完成情况。" />
  <EmptyState v-if="!model.allowed" level="page" title="当前角色没有此页面的访问权限。" :action="{ label: '返回学习首页', href: '#/home' }" />
  <template v-else>
    <FilterBar class="report-filterbar">
      <div class="report-filter-main">
        <div class="filter-options">
          <el-select class="zx-filter" :model-value="model.filters.reportDept" placeholder="全部部门" aria-label="报表部门" clearable @change="setFilter('reportDept', $event || '')">
            <el-option v-for="dept in model.deptOptions" :key="dept" :label="dept" :value="dept" />
          </el-select>
          <el-select class="zx-filter" :model-value="model.filters.reportCourse" placeholder="全部课程" aria-label="报表课程" clearable @change="setFilter('reportCourse', $event || '')">
            <el-option v-for="course in model.courseOptions" :key="course.id" :label="course.title" :value="course.id" />
          </el-select>
          <el-select class="zx-filter" :model-value="model.filters.reportTask" placeholder="全部任务" aria-label="报表任务" clearable @change="setFilter('reportTask', $event || '')">
            <el-option v-for="task in model.taskOptions" :key="task.id" :label="taskLabel(task)" :value="task.id" />
          </el-select>
        </div>
        <DateRangePicker :from="model.filters.reportFrom || ''" :to="model.filters.reportTo || ''" @change="setRange" />
        <div class="report-toolbar-actions">
          <Button variant="text" @click="reset">重置</Button>
          <Button variant="primary" data-act="export"><span v-html="icon('download')" />导出 Excel</Button>
        </div>
      </div>
      <p class="footnote report-date-hint">日期按章节最近一次学习记录及任务截止日期筛选。</p>
    </FilterBar>
    <div class="stats">
      <StatCard v-for="[label, value] in model.stats" :key="label" :label="label" :value="value" />
    </div>
    <div class="report-body">
      <section class="panel pad report-dept-panel">
        <h2>部门任务完成率</h2>
        <div class="report-dept-bars">
          <div v-for="row in model.departments.items" :key="row.dept" class="barrow">
            <span>{{ row.dept }}</span>
            <ProgressBar :value="row.width" :label="`${row.dept}完成率`" />
            <b>{{ row.rate }}</b>
          </div>
          <p v-if="!model.departments.total" class="footnote">当前范围暂无部门数据。</p>
        </div>
        <Pagination :page="model.departments.page" :page-size="8" :total="model.departments.total" unit="个部门" label="部门分页" @update:page="setPage('report-depts', $event)" />
        <p class="footnote">按指派人次统计。一个人在两项任务中分别计数，未获指派显示为「—」。</p>
      </section>
      <section class="panel pad report-detail-panel">
        <Tabs label="报表明细" :model-value="model.tab" :options="reportTabs" @update:model-value="selectTab" />
        <DataTable v-if="model.rows.length" :columns="model.columns" :rows="model.rows" />
        <EmptyState v-else level="module" title="当前筛选范围没有学习记录。" icon-name="" />
        <Pagination :page="model.detail.page" :page-size="10" :total="model.detail.total" unit="条" label="明细分页" @update:page="setPage('report', $event)" />
      </section>
    </div>
  </template>
</template>
