<script setup lang="ts">
import { computed, ref } from 'vue'
import { managedCourse } from '../domain/courses'
import { workspaceGroups } from '../domain/navigation'
import { completionTrend, computeReportData, formatPercent, reportDuration, shownRoles } from '../domain/reports'
import { assignmentTitle, managedTaskRows, scopedTasks, phaseLabel } from '../domain/tasks'
import { useSessionStore } from '../stores/session'
import BatchAssignDialog from '../components/BatchAssignDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiIcon from '../components/UiIcon.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const showAssign = ref(false)
const feedback = ref('')

const permissions = computed(() => snapshot.value?.state.permissions || [])
const canEdit = computed(() => permissions.value.includes('course.edit'))
const canPublish = computed(() => permissions.value.includes('course.publish'))
const canAssign = computed(() => permissions.value.includes('task.assign'))
const canReport = computed(() => permissions.value.includes('report.view'))

const managedCourses = computed(() => {
  if (!snapshot.value || !canEdit.value) return []
  return (snapshot.value.state.courses || []).filter(course => managedCourse(course, snapshot.value!))
})

const pendingCourses = computed(() => {
  if (!snapshot.value || !canPublish.value) return []
  const edits = snapshot.value.state.edits || {}
  return managedCourses.value.filter(course => managedCourse(course, snapshot.value!, 'course.publish') && (edits[course.id] || course).status === '待审核')
})

const tasks = computed(() => (snapshot.value && canAssign.value ? scopedTasks(snapshot.value) : []))
const rows = computed(() => snapshot.value ? managedTaskRows(snapshot.value.state, tasks.value) : [])
const urgent = computed(() => rows.value.filter(row => row.phase === 'late' || row.phase === 'due'))
const ongoing = computed(() => rows.value.filter(row => row.phase === 'open' || row.phase === 'due'))
const lateCount = computed(() => urgent.value.reduce((total, row) =>
  total + (row.phase === 'late' ? row.task.people.length - row.finished : 0), 0))

const report = computed(() =>
  snapshot.value && canReport.value
    ? computeReportData(snapshot.value, { reportDept: '', reportCourse: '', reportTask: '', reportFrom: '', reportTo: '' })
    : null,
)

const expanded = ref(false)
const days = ref(7)
const trend = computed(() => snapshot.value && report.value
  ? completionTrend(snapshot.value.state, report.value.items, days.value) : [])
const peak = computed(() => Math.max(0, ...trend.value.map(day => day.count)))
const stats = computed(() => {
  if (report.value) {
    const required = report.value.metricPairs
    const completed = required.filter(pair => pair.done).length
    const [studyTime, unit] = reportDuration(report.value.items)
    const learners = new Set(report.value.items.filter(item => item.started).map(item => item.p[0])).size
    const finishedCourses = report.value.items.filter(item => item.pct === 100).length
    return [
      { label: '必修完成率', value: formatPercent(completed, required.length), icon: 'chart', route: 'reports', detail: required.length ? `已完成 ${completed} / ${required.length} 人次` : '暂无必修指派' },
      { label: '学习人数', value: String(learners), icon: 'people', route: 'reports', tab: 'people', detail: '有学习记录的学员' },
      ...(canAssign.value ? [
        { label: '进行中任务', value: String(ongoing.value.length), icon: 'assign', route: 'assign', phase: 'ongoing', detail: '含即将截止的任务' },
        { label: '逾期人次', value: String(lateCount.value), icon: 'clock', route: 'assign', phase: 'late', detail: '未完成的逾期指派' },
      ] : [
        { label: '课程完成人次', value: String(finishedCourses), icon: 'book', route: 'reports', tab: 'courses', detail: '按学员与课程计数' },
        { label: '累计学习时长', value: String(studyTime), icon: 'clock', route: 'reports', detail: unit },
      ]),
    ]
  }
  const items: { label: string; value: string; icon: string; route: string; detail: string }[] = []
  if (canEdit.value) {
    items.push({
      label: '已发布课程',
      value: String(managedCourses.value.filter(course => course.status === '已发布').length),
      icon: 'book',
      route: 'editor',
      detail: '门',
    })
  }
  if (canAssign.value) {
    items.push({ label: '已指派任务', value: String(tasks.value.length), icon: 'assign', route: 'assign', detail: '项' })
  }
  return items
})

const departmentRanking = computed(() => {
  if (!report.value) return []
  const required = report.value.metricPairs
  return [...new Set(report.value.ps.map(person => person[2]))]
    .map(dept => {
      const assigned = required.filter(pair => pair.p[2] === dept)
      const completed = assigned.filter(pair => pair.done).length
      return {
        dept,
        assigned: assigned.length,
        completed,
        rate: assigned.length ? Math.round((100 * completed) / assigned.length) : 0,
      }
    })
    .filter(row => row.assigned > 0)
    .sort((a, b) => a.rate - b.rate || b.assigned - a.assigned)
    .slice(0, 5)
})

const tools = computed(() => snapshot.value ? workspaceGroups(snapshot.value, true)
  .flatMap(group => group.items).filter(item => item.route !== 'admin-home') : [])
const queue = computed(() => [
  ...urgent.value.map(({task, finished, phase}) => ({
    label: phaseLabel(phase), late: phase === 'late', route: 'task-detail', id: task.id,
    title: assignmentTitle(task, snapshot.value?.state.courses),
    detail: `${task.due} 截止 · ${task.people.length - finished} 人未完成`,
  })),
  ...pendingCourses.value.map(course => ({
    label: '待审核', late: false, route: 'admin-course-detail', id: course.id,
    title: (snapshot.value?.state.edits?.[course.id] || course).title, detail: course.dept,
  })),
])

async function handleAssigned(message: string) {
  showAssign.value = false
  feedback.value = message
  await session.load()
}
</script>

<template>
  <template v-if="snapshot">
    <PageHeader
      title="工作台"
      :description="`${snapshot.user.dept} · ${shownRoles(snapshot.user.roles).join('、')}`"
    >
      <div class="actions desk-actions">
        <RouterLink v-if="canEdit" class="btn" :class="{ primary: !canAssign }" :to="{ name: 'course-editor', params: { id: 'new' } }">新建课程</RouterLink>
        <UiButton v-if="canAssign" primary icon="plus" :disabled="!!session.error" @click="showAssign = true">
          指派任务
        </UiButton>
      </div>
    </PageHeader>

    <UiBanner v-if="feedback">{{ feedback }}</UiBanner>

    <div class="admin-overview">
      <section v-if="stats.length" class="overview-stats" aria-label="培训统计">
        <RouterLink
          v-for="(stat, index) in stats"
          :key="stat.label"
          class="panel overview-stat"
          :class="{ 'is-lead': index === 0 }"
          :to="{ name: stat.route, query: 'phase' in stat ? { phase: String(stat.phase) } : 'tab' in stat ? { tab: String(stat.tab) } : {} }"
        >
          <span><UiIcon :name="stat.icon" />{{ stat.label }}</span>
          <strong>{{ stat.value }}</strong>
          <small>{{ stat.detail }}</small>
        </RouterLink>
      </section>

      <div class="desk-columns">
        <div v-if="canPublish || canAssign || !canReport" class="desk-stack">
          <section v-if="canPublish || canAssign" class="panel pad overview-inbox">
            <div class="sec-title">
              <h2>待处理事项 <span class="count">{{ queue.length }}</span></h2>
              <button v-if="queue.length > 4" class="linkbtn" type="button" :aria-expanded="expanded" @click="expanded = !expanded">{{ expanded ? '收起' : '查看全部' }}</button>
            </div>
            <RouterLink v-for="item in queue.slice(0, expanded ? queue.length : 4)" :key="item.route + item.id"
              class="overview-item" :to="{ name: item.route, params: { id: item.id } }">
              <span class="queue-tag" :class="{ late: item.late }">{{ item.label }}</span>
              <span><b>{{ item.title }}</b><small>{{ item.detail }}</small></span>
              <UiIcon name="chevr" />
            </RouterLink>
            <p v-if="!queue.length" class="overview-empty">暂无待处理事项。</p>
          </section>

          <section v-if="canAssign" class="panel pad overview-tasks">
            <div class="sec-title">
              <h2>进行中的培训任务</h2>
              <RouterLink class="linkbtn" :to="{ name: 'assign' }">全部任务<UiIcon name="chevr" /></RouterLink>
            </div>
            <RouterLink v-for="{ task, finished } in ongoing.slice(0, 5)" :key="task.id" class="desk-row"
              :to="{ name: 'task-detail', params: { id: task.id } }">
              <b :title="assignmentTitle(task, snapshot.state.courses)">{{ assignmentTitle(task, snapshot.state.courses) }}</b>
              <span class="track"><i :style="{ width: (100 * finished / (task.people.length || 1)) + '%' }" /></span>
              <small>{{ finished }}/{{ task.people.length }} 人完成 · {{ task.due }} 截止</small>
              <UiIcon name="chevr" />
            </RouterLink>
            <p v-if="!ongoing.length" class="overview-empty">暂无进行中的任务。</p>
          </section>

          <section v-if="!canAssign && !canReport" class="panel pad">
            <div class="sec-title"><h2>常用操作</h2></div>
            <RouterLink v-for="item in tools" :key="item.route" class="desk-row" :to="{ name: item.route }">
              <UiIcon :name="item.icon" /><b>{{ item.title }}</b><UiIcon name="chevr" />
            </RouterLink>
          </section>
        </div>

        <div v-if="report" class="desk-stack overview-insights">
          <section class="panel pad">
            <div class="sec-title">
              <h2>章节完成人次</h2>
              <div class="sectabs">
                <button v-for="n in [7, 30]" :key="n" type="button" class="pill" :class="{ sel: days === n }" :aria-pressed="days === n" @click="days = n">近{{ n }}天</button>
              </div>
            </div>
            <template v-if="peak">
              <div class="trend-bars" role="img" :aria-label="trend.map(day => day.date + ' 完成 ' + day.count + ' 人次').join('，')">
                <span v-for="day in trend" :key="day.date" :title="day.date + ' · ' + day.count + ' 人次'">
                  <i :style="{ height: (day.count / peak * 100) + '%' }" />
                </span>
              </div>
              <div class="trend-labels"><span>{{ trend[0].date.slice(5) }}</span><b>共 {{ trend.reduce((sum, day) => sum + day.count, 0) }} 人次</b><span>今天</span></div>
            </template>
            <p v-else class="overview-empty">近 {{ days }} 天暂无章节完成记录。</p>
          </section>
          <section class="panel pad overview-ranking">
            <div class="sec-title">
              <h2>部门必修完成率</h2>
              <RouterLink class="linkbtn" :to="{ name: 'reports' }">
                学习报表 <UiIcon name="chevr" />
              </RouterLink>
            </div>
            <template v-if="departmentRanking.length">
              <div v-for="row in departmentRanking" :key="row.dept" class="dept-result">
                <span>{{ row.dept }}</span>
                <small>{{ row.completed }} / {{ row.assigned }} 人次</small>
                <b>{{ row.rate }}%</b>
                <span class="track"><i :style="{ width: `${row.rate}%` }" /></span>
              </div>
            </template>
            <p v-else class="overview-empty">指派必修任务后，这里会显示各部门的完成情况。</p>
          </section>
        </div>
      </div>
    </div>

    <BatchAssignDialog v-if="showAssign" @close="showAssign = false" @assigned="handleAssigned" />
  </template>
</template>
