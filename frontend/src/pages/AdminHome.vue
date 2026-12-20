<script setup lang="ts">
import { computed, ref } from 'vue'
import { managedCourse } from '../domain/courses'
import { navigation } from '../domain/navigation'
import { computeReportData, formatPercent, reportDuration, shownRoles } from '../domain/reports'
import { assignmentTitle, scopedTasks, taskDoneForPerson, taskOpen } from '../domain/tasks'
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
  return managedCourses.value.filter(course => (edits[course.id] || course).status === '待审核')
})

const tasks = computed(() => (snapshot.value && canAssign.value ? scopedTasks(snapshot.value) : []))
const overdueTasks = computed(() => {
  if (!snapshot.value) return []
  const state = snapshot.value.state
  return tasks.value
    .filter(task => {
      if (!taskOpen(task)) return false
      const unfinished = task.people.some(person => !taskDoneForPerson(state, task, person))
      if (!unfinished) return false
      const dueTs = Date.parse(`${task.due}T00:00:00Z`)
      const nowDay = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date())
      return dueTs < Date.parse(`${nowDay}T00:00:00Z`)
    })
    .sort((a, b) => a.due.localeCompare(b.due))
})

const report = computed(() =>
  snapshot.value && canReport.value
    ? computeReportData(snapshot.value, { reportDept: '', reportCourse: '', reportTask: '', reportFrom: '', reportTo: '' })
    : null,
)

const stats = computed(() => {
  if (report.value) {
    const required = report.value.metricPairs
    const completed = required.filter(pair => pair.done).length
    const [studyTime, unit] = reportDuration(report.value.items)
    const learners = new Set(report.value.items.filter(item => item.started).map(item => item.p[0])).size
    const finishedCourses = report.value.items.filter(item => item.pct === 100).length
    return [
      { label: '必修完成率', value: formatPercent(completed, required.length), icon: 'chart', route: 'reports', detail: required.length ? `已完成 ${completed} / ${required.length} 人次` : '暂无必修指派' },
      { label: '学习人数', value: String(learners), icon: 'people', route: 'reports', detail: '有学习记录的学员' },
      { label: '课程完成人次', value: String(finishedCourses), icon: 'book', route: 'reports', detail: '按学员与课程计数' },
      { label: '累计学习时长', value: String(studyTime), icon: 'clock', route: 'reports', detail: unit },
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

const shortcutGroups = computed(() => {
  if (!snapshot.value) return []
  return navigation(snapshot.value)
    .filter(group => group.title !== '学习空间')
    .map(group => ({
      title: group.title === '管理后台' ? '教学' : group.title === '组织权限' ? '组织' : '系统',
      items: group.items.filter(item => item.route !== 'admin-home'),
    }))
    .filter(group => group.items.length > 0)
})

const activeAccountsCount = computed(
  () => snapshot.value?.state.accounts?.filter(account => account.status === 'active').length || 0,
)
const publishedCoursesCount = computed(() => managedCourses.value.filter(course => course.status === '已发布').length)
const totalShortcutCount = computed(() => shortcutGroups.value.reduce((sum, group) => sum + group.items.length, 0))
const singleShortcutGroup = computed(() => shortcutGroups.value.length === 1)
const shortcutColumns = computed(() => {
  const groups = shortcutGroups.value
  if (groups.length >= 3) return [[groups[0]], groups.slice(1)]
  return groups.map(group => [group])
})

function shortcutMeta(route: string): string {
  const state = snapshot.value?.state
  if (!state) return ''
  if (route === 'editor') return `${publishedCoursesCount.value} 门已发布`
  if (route === 'assign') return `${tasks.value.length} 项任务`
  if (route === 'reports' && report.value) return `${report.value.ps.length} 位学员`
  if (route === 'path-admin' && Array.isArray(state.managedPaths)) return `${state.managedPaths.length} 条路径`
  if (route === 'operations' && Array.isArray(state.announcements)) return `${state.announcements.length} 条公告`
  if (route === 'departments' && Array.isArray(snapshot.value?.depts)) return `${snapshot.value.depts.length} 个部门`
  if (route === 'users' && state.accounts) return `${activeAccountsCount.value} 个启用账号`
  if (route === 'roles' && Array.isArray(state.rolePolicies)) return `${state.rolePolicies.length} 类角色`
  if (route === 'dingtalk' && state.dingtalkSso) return '已开启 SSO'
  return ''
}

function unfinishedCount(taskId: string): number {
  const task = overdueTasks.value.find(item => item.id === taskId)
  if (!task || !snapshot.value) return 0
  return task.people.filter(person => !taskDoneForPerson(snapshot.value!.state, task, person)).length
}

const extraItems = computed(() => [
  ...overdueTasks.value.slice(3).map(task => ({
    kind: 'task' as const,
    id: task.id,
    title: assignmentTitle(task, snapshot.value?.state.courses),
    detail: `${task.due} 截止 · ${unfinishedCount(task.id)} 人未完成`,
  })),
  ...pendingCourses.value.slice(3).map(course => ({
    kind: 'course' as const,
    id: course.id,
    title: (snapshot.value?.state.edits?.[course.id] || course).title,
    detail: course.dept,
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
      title="管理概览"
      :description="`${snapshot.user.dept} · ${shownRoles(snapshot.user.roles).join('、')}`"
    >
      <div class="actions">
        <UiButton v-if="canAssign" primary icon="plus" :disabled="!!session.error" @click="showAssign = true">
          指派任务
        </UiButton>
        <RouterLink class="btn" :to="{ name: 'home' }">
          <UiIcon name="book" />进入学习空间
        </RouterLink>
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
          :to="{ name: stat.route }"
        >
          <span><UiIcon :name="stat.icon" />{{ stat.label }}</span>
          <strong>{{ stat.value }}</strong>
          <small>{{ stat.detail }}</small>
        </RouterLink>
      </section>

      <div v-if="canPublish || canAssign || report" class="overview-work">
        <section v-if="canPublish || canAssign" class="panel pad overview-inbox">
          <div class="sec-title">
            <h2>待处理事项 <span class="count">{{ overdueTasks.length + pendingCourses.length }}</span></h2>
          </div>

          <template v-if="overdueTasks.length || pendingCourses.length">
            <RouterLink
              v-for="task in overdueTasks.slice(0, 3)"
              :key="`task-${task.id}`"
              class="overview-item"
              :to="{ name: 'task-detail', params: { id: task.id } }"
            >
              <span class="queue-tag late">已逾期</span>
              <span>
                <b>{{ assignmentTitle(task, snapshot.state.courses) }}</b>
                <small>{{ task.due }} 截止 · {{ unfinishedCount(task.id) }} 人未完成</small>
              </span>
              <UiIcon name="chevr" />
            </RouterLink>

            <RouterLink
              v-for="course in pendingCourses.slice(0, 3)"
              :key="`course-${course.id}`"
              class="overview-item"
              :to="{ name: 'admin-course-detail', params: { id: course.id } }"
            >
              <span class="queue-tag">待审核</span>
              <span>
                <b>{{ (snapshot.state.edits?.[course.id] || course).title }}</b>
                <small>{{ course.dept }}</small>
              </span>
              <UiIcon name="chevr" />
            </RouterLink>

            <details v-if="extraItems.length" class="ui-disclosure overview-more">
              <summary><span>查看其余 {{ extraItems.length }} 项待办</span><UiIcon name="down" /></summary>
              <RouterLink
                v-for="item in extraItems"
                :key="`${item.kind}-${item.id}`"
                class="overview-item"
                :to="item.kind === 'task' ? { name: 'task-detail', params: { id: item.id } } : { name: 'admin-course-detail', params: { id: item.id } }"
              >
                <span class="queue-tag" :class="{ late: item.kind === 'task' }">{{ item.kind === 'task' ? '已逾期' : '待审核' }}</span>
                <span>
                  <b>{{ item.title }}</b>
                  <small>{{ item.detail }}</small>
                </span>
                <UiIcon name="chevr" />
              </RouterLink>
            </details>
          </template>
          <p v-else class="overview-empty">暂无逾期任务或待审核课程。</p>
        </section>

        <section v-if="report" class="panel pad overview-ranking">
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

      <section v-if="shortcutGroups.length" class="panel pad overview-shortcuts">
        <div class="sec-title">
          <h2>管理入口</h2>
          <span class="shortcuts-summary">{{ totalShortcutCount }} 项功能</span>
        </div>

        <div class="overview-groups" :class="{ 'is-single': singleShortcutGroup }">
          <div v-for="(column, columnIndex) in shortcutColumns" :key="columnIndex" class="overview-group-column">
            <div v-for="group in column" :key="group.title" class="overview-group-card">
              <div class="overview-group-head">
                <h3>{{ group.title }}</h3>
                <span class="overview-group-count">{{ group.items.length }}</span>
              </div>
              <div class="overview-group-links">
                <RouterLink
                  v-for="item in group.items"
                  :key="item.route"
                  class="overview-shortcut-link"
                  :to="{ name: item.route }"
                >
                  <span class="shortcut-icon-badge" aria-hidden="true">
                    <UiIcon :name="item.icon" />
                  </span>
                  <span class="shortcut-title">{{ item.title }}</span>
                  <span class="shortcut-meta">
                    <small v-if="shortcutMeta(item.route)" class="shortcut-badge">{{ shortcutMeta(item.route) }}</small>
                    <UiIcon name="chevr" class="shortcut-chevron" />
                  </span>
                </RouterLink>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>

    <BatchAssignDialog v-if="showAssign" @close="showAssign = false" @assigned="handleAssigned" />
  </template>
</template>
