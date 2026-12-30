<script setup lang="ts">
import { useRouteTab } from '../domain/routeTab'
import { computed, reactive, ref, watch } from 'vue'
import {
  buildReportRows,
  computeReportData,
  formatPercent,
  reportDuration,
  reportableCourses,
  scopedReportPeople,
  type ReportTab,
} from '../domain/reports'
import { assignmentTitle } from '../domain/tasks'
import { useSessionStore } from '../stores/session'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import UiCell from '../components/UiCell.vue'
import UiDateRange from '../components/UiDateRange.vue'
import UiIcon from '../components/UiIcon.vue'
import UiPagination from '../components/UiPagination.vue'
import UiSelect from '../components/UiSelect.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)

const filters = reactive({
  reportDept: '',
  reportCourse: '',
  reportTask: '',
  reportFrom: '',
  reportTo: '',
})
const activeTab = useRouteTab<ReportTab>({ '': '部门汇总', people: '人员明细', courses: '课程明细', chapters: '章节明细' })
const reportPage = ref(1)
const deptPage = ref(1)

const reportTabs: ReportTab[] = ['部门汇总', '课程明细', '人员明细', '章节明细']

const courses = computed(() => (snapshot.value ? reportableCourses(snapshot.value) : []))
const scopedPeople = computed(() => (snapshot.value ? scopedReportPeople(snapshot.value) : []))
const departments = computed(() => {
  if (!snapshot.value) return []
  const grants = (snapshot.value.state.grants || []).filter(
    grant => grant.permissions.includes('report.view') || grant.permissions.includes('task.assign'),
  )
  const deptOnly = grants.length ? !grants.some(grant => grant.scope === 'all') : false
  const managed = snapshot.value.state.managedDepts?.length
    ? snapshot.value.state.managedDepts
    : [snapshot.value.user.dept]
  return snapshot.value.depts.filter(dept => !deptOnly || managed.includes(dept))
})

const availableTasks = computed(() => {
  if (!snapshot.value) return []
  const courseIds = new Set(courses.value.map(course => course.id))
  const personIds = new Set(scopedPeople.value.map(person => person[0]))
  return (snapshot.value.state.tasks || []).filter(
    task =>
      task.state !== 'withdrawn' &&
      courseIds.has(task.course) &&
      (!filters.reportCourse || task.course === filters.reportCourse) &&
      task.people.some(id => personIds.has(id)),
  )
})

const dataset = computed(() =>
  snapshot.value
    ? computeReportData(snapshot.value, filters)
    : { cs: [], ps: [], pairs: [], metricPairs: [], optionalTask: false, items: [], chapters: [] },
)

const tableData = computed(() => buildReportRows(dataset.value, activeTab.value))
const pagedRows = computed(() => tableData.value.rows.slice((reportPage.value - 1) * 10, reportPage.value * 10))
const durationParts = computed(() => reportDuration(dataset.value.items))

const stats = computed(() => {
  const data = dataset.value
  const tasks = data.metricPairs
  return [
    { label: '学习人数', value: String(new Set(data.items.filter(item => item.started).map(item => item.p[0])).size), unit: '' },
    { label: data.optionalTask ? '任务完成率' : '必修完成率', value: formatPercent(tasks.filter(t => t.done).length, tasks.length), unit: '' },
    { label: '已完成课程人次', value: String(data.items.filter(item => item.pct === 100).length), unit: '' },
    { label: '累计学习时长', value: String(durationParts.value[0]), unit: durationParts.value[1] },
  ]
})

const departmentBars = computed(() => {
  const tasks = dataset.value.metricPairs
  return [...new Set(dataset.value.ps.map(person => person[2]))]
    .map(dept => {
      const assigned = tasks.filter(pair => pair.p[2] === dept)
      const completed = assigned.filter(pair => pair.done).length
      return {
        dept,
        assigned: assigned.length,
        completed,
        rate: formatPercent(completed, assigned.length),
      }
    })
    .filter(row => row.assigned > 0)
})
const pagedDepts = computed(() => departmentBars.value.slice((deptPage.value - 1) * 8, deptPage.value * 8))

const activeTags = computed(() => {
  const tags: { key: 'reportDept' | 'reportCourse' | 'reportTask' | 'date'; label: string }[] = []
  if (filters.reportDept) tags.push({ key: 'reportDept', label: filters.reportDept })
  if (filters.reportCourse) {
    const title = courses.value.find(c => c.id === filters.reportCourse)?.title
    if (title) tags.push({ key: 'reportCourse', label: title })
  }
  if (filters.reportTask) {
    const task = availableTasks.value.find(t => t.id === filters.reportTask)
    if (task) tags.push({ key: 'reportTask', label: `${assignmentTitle(task, courses.value)} · ${task.due}` })
  }
  if (filters.reportFrom && filters.reportTo) {
    tags.push({ key: 'date', label: `${filters.reportFrom} 至 ${filters.reportTo}` })
  }
  return tags
})

const exportUrl = computed(() => {
  const query = new URLSearchParams({
    tab: activeTab.value,
    dept: filters.reportDept,
    course: filters.reportCourse,
    task: filters.reportTask,
    from: filters.reportFrom,
    to: filters.reportTo,
  })
  return `/api/report.xlsx?${query.toString()}`
})

watch(
  () => [filters.reportDept, filters.reportCourse],
  () => {
    filters.reportTask = ''
  },
)
watch([filters, activeTab], () => {
  reportPage.value = 1
  deptPage.value = 1
})

watch(() => tableData.value.rows.length, count => {
  reportPage.value = Math.min(reportPage.value, Math.max(1, Math.ceil(count / 10)))
})
watch(() => departmentBars.value.length, count => {
  deptPage.value = Math.min(deptPage.value, Math.max(1, Math.ceil(count / 8)))
})

function resetFilters() {
  Object.assign(filters, { reportDept: '', reportCourse: '', reportTask: '', reportFrom: '', reportTo: '' })
}

function removeTag(key: 'reportDept' | 'reportCourse' | 'reportTask' | 'date') {
  if (key === 'date') {
    filters.reportFrom = ''
    filters.reportTo = ''
  } else {
    filters[key] = ''
  }
}
</script>

<template>
  <template v-if="snapshot">
    <PageHeader title="学习报表" description="汇总当前可见范围内的学习记录和任务完成情况。">
      <a class="btn primary" :href="exportUrl"><UiIcon name="download" />导出 Excel</a>
    </PageHeader>

    <div class="panel filterbar report-filterbar" role="group" aria-label="报表筛选">
      <div class="report-filter-main">
        <div class="report-filter-controls">
          <UiSelect
            v-model="filters.reportDept"
            aria-label="报表部门"
            :active="Boolean(filters.reportDept)"
            :options="[
              { value: '', label: '全部部门' },
              ...departments.map(dept => ({ value: dept, label: dept })),
            ]"
          />
          <UiSelect
            v-model="filters.reportCourse"
            aria-label="报表课程"
            :active="Boolean(filters.reportCourse)"
            :options="[
              { value: '', label: '全部课程' },
              ...courses.map(course => ({ value: course.id, label: course.title })),
            ]"
          />
          <UiSelect
            v-model="filters.reportTask"
            aria-label="报表任务"
            :active="Boolean(filters.reportTask)"
            :options="[
              { value: '', label: '全部任务' },
              ...availableTasks.map(task => ({ value: task.id, label: `${assignmentTitle(task, courses)} · ${task.due}` })),
            ]"
          />
          <UiDateRange
            id="report-range"
            :from="filters.reportFrom"
            :to="filters.reportTo"
            @change="filters.reportFrom = $event.from; filters.reportTo = $event.to"
          />
        </div>
      </div>
      <div class="report-filter-note">
        <p class="footnote">日期按章节最近一次学习记录及任务截止日期筛选。</p>
        <button v-if="activeTags.length" type="button" class="linkbtn" @click="resetFilters">重置</button>
      </div>
    </div>

    <div v-if="activeTags.length" class="filter-tags" role="group" aria-label="已选筛选条件">
      <button
        v-for="tag in activeTags"
        :key="tag.key"
        type="button"
        class="filter-tag"
        :aria-label="`移除 ${tag.label}`"
        @click="removeTag(tag.key)"
      >
        <span>{{ tag.label }}</span>
        <i aria-hidden="true"><UiIcon name="x" /></i>
      </button>
    </div>

    <div class="stats report-stats">
      <div v-for="stat in stats" :key="stat.label" class="stat">
        <small>{{ stat.label }}</small>
        <strong>
          {{ stat.value }}
          <span v-if="stat.unit" class="report-stat-unit">{{ stat.unit }}</span>
        </strong>
      </div>
    </div>

    <div class="report-body">
      <section class="panel pad report-detail-panel">
        <div class="tabbar report-detail-tabs" role="group" aria-label="报表明细">
          <button
            v-for="tab in reportTabs"
            :key="tab"
            type="button"
            class="tab"
            :class="{ sel: activeTab === tab }"
            :aria-pressed="activeTab === tab"
            @click="activeTab = tab"
          >
            {{ tab }}
          </button>
        </div>

        <template v-if="pagedRows.length">
          <div class="tablewrap">
            <table class="mobile-table mobile-report" role="table">
              <thead>
                <tr>
                  <th v-for="head in tableData.heads" :key="head">{{ head }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, rowIndex) in pagedRows" :key="rowIndex" role="row">
                  <UiCell
                    v-for="(value, cellIndex) in row"
                    :key="cellIndex"
                    :label="cellIndex > 0 ? tableData.heads[cellIndex] : ''"
                    :title="String(value).length > 18 ? String(value) : undefined"
                  >
                    {{ value }}
                  </UiCell>
                </tr>
              </tbody>
            </table>
          </div>
          <UiPagination :page="reportPage" :total="tableData.rows.length" :page-size="10" @change="reportPage = $event" />
        </template>
        <EmptyState v-else message="当前筛选范围没有学习记录。" />
      </section>

      <section class="panel pad report-dept-panel">
        <h2>{{ dataset.optionalTask ? '部门任务完成率' : '部门必修任务完成率' }}</h2>
        <div class="report-dept-bars">
          <template v-if="pagedDepts.length">
            <div v-for="row in pagedDepts" :key="row.dept" class="barrow">
              <span>{{ row.dept }}</span>
              <span class="track"><i :style="{ width: `${row.assigned ? (100 * row.completed) / row.assigned : 0}%` }" /></span>
              <b>{{ row.rate }}</b>
            </div>
          </template>
          <p v-else class="footnote">当前筛选范围内没有已指派的任务。</p>
        </div>
        <UiPagination :page="deptPage" :total="departmentBars.length" :page-size="8" @change="deptPage = $event" />
        <p v-if="pagedDepts.length" class="footnote">按指派人次统计。同一人参加多项任务时按任务分别计数。</p>
      </section>
    </div>
  </template>
</template>
