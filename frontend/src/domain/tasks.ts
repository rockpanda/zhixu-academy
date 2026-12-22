import type { AcademyState, Course, LearningTask, Snapshot, TaskDetail } from '../api/types.ts'
import { canLearn, progress, record, todayShanghai } from './courses.ts'

export type TaskPhase = 'open' | 'due' | 'late' | 'done' | 'ended' | 'withdrawn'

export const TASK_PHASES: { value: '' | TaskPhase; label: string }[] = [
  { value: '', label: '全部状态' },
  { value: 'open', label: '进行中' },
  { value: 'due', label: '即将截止' },
  { value: 'late', label: '已逾期' },
  { value: 'done', label: '已完成' },
  { value: 'ended', label: '已结束' },
  { value: 'withdrawn', label: '已撤回' },
]

export const ROSTER_TABS: { key: 'done' | 'started' | 'new'; label: string }[] = [
  { key: 'done', label: '已完成' },
  { key: 'started', label: '进行中' },
  { key: 'new', label: '未开始' },
]

export function taskOpen(task: Pick<LearningTask, 'state'>): boolean {
  return !task.state || task.state === 'active'
}

export function daysUntilDue(due: string, baseToday = todayShanghai()): number {
  return Math.round((Date.parse(`${due}T00:00:00Z`) - Date.parse(`${baseToday}T00:00:00Z`)) / 86400000)
}

export function addDaysShanghai(offsetDays: number, baseToday = todayShanghai()): string {
  const date = new Date(`${baseToday}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + offsetDays)
  return date.toISOString().slice(0, 10)
}

export function assignmentTitle(task: Pick<LearningTask, 'title' | 'course' | 'courseTitle'>, courses: Course[] = []): string {
  return task.title || courses.find(course => course.id === task.course)?.title || task.courseTitle || '课程已不可用'
}

export function assignmentPhase(
  task: Pick<LearningTask, 'state' | 'due'>,
  peopleCount: number,
  finishedCount: number,
  baseToday = todayShanghai(),
): TaskPhase {
  if (task.state === 'ended' || task.state === 'withdrawn') return task.state
  if (peopleCount > 0 && finishedCount === peopleCount) return 'done'
  const left = daysUntilDue(task.due, baseToday)
  return left < 0 ? 'late' : left <= 3 ? 'due' : 'open'
}

export function phaseLabel(phase: TaskPhase): string {
  return TASK_PHASES.find(item => item.value === phase)?.label || '进行中'
}

export function phaseTone(phase: TaskPhase): string {
  if (phase === 'late') return 'danger'
  if (phase === 'due') return 'amber'
  if (phase === 'done') return 'success'
  if (phase === 'ended' || phase === 'withdrawn') return 'neutral'
  return ''
}

export function taskDoneForPerson(state: AcademyState, task: LearningTask, person: string, baseToday = todayShanghai()): boolean {
  if (task.completedPeople) return task.completedPeople.includes(person)
  const course = state.courses?.find(item => item.id === task.course)
  if (!course || progress(state, course, person) < 100) return false
  const last = course.chapters
    .map(chapter => record(state, course, chapter, person).completedAt || baseToday)
    .sort()
    .at(-1) || baseToday
  return Boolean(task.late || last <= task.due)
}

export function scopedTasks(snapshot: Snapshot): LearningTask[] {
  const { state, people, user } = snapshot
  const tasks = state.tasks || []
  if (state.managedTasks) {
    const allowed = new Set(state.managedTasks)
    return tasks.filter(task => allowed.has(task.id))
  }
  const managedDepts = state.managedDepts?.length ? state.managedDepts : [user.dept]
  const grants = (state.grants || []).filter(grant => grant.permissions.includes('task.assign'))
  const allScope = grants.some(grant => grant.scope === 'all')
  if (allScope) return tasks
  const deptByPerson = new Map(people.map(([id, , dept]) => [id, dept]))
  return tasks.filter(task =>
    managedDepts.includes(task.source) &&
    task.people.every(personId => {
      const dept = personId === 'me' ? user.dept : deptByPerson.get(personId)
      return Boolean(dept && managedDepts.includes(dept))
    }),
  )
}

export interface ManagedTaskRow {
  task: LearningTask
  courseTitle: string
  finished: number
  phase: TaskPhase
}

export interface TaskListFilters {
  query: string
  phase: string
  course: string
  from: string
  to: string
}

export function filterManagedTasks(rows: ManagedTaskRow[], filters: TaskListFilters): ManagedTaskRow[] {
  const words = filters.query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  return rows.filter(({ task, courseTitle, phase }) => {
    const haystack = [task.title, courseTitle, task.source, task.onboardingPack?.title]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return (!filters.phase || filters.phase === phase || (filters.phase === 'ongoing' && (phase === 'open' || phase === 'due'))) &&
      (!filters.course || filters.course === task.course) &&
      (!filters.from || task.due >= filters.from) &&
      (!filters.to || task.due <= filters.to) &&
      words.every(word => haystack.includes(word))
  })
}

export function buildReminderText(task: Pick<TaskDetail, 'title' | 'due' | 'people'>, baseToday = todayShanghai()): string {
  const pending = task.people.filter(person => person.available && person.state !== 'done')
  if (!pending.length) return ''
  const names = pending.map(person => person.name).join('、')
  const recipients = names.length <= 800 ? names : `${pending.length} 位尚未完成该任务的同事`
  const deadlineClause = daysUntilDue(task.due, baseToday) < 0 ? '尽快完成已逾期的' : `在 ${task.due} 前完成`
  return `【学习任务提醒】请${recipients}${deadlineClause}「${task.title}」。请登录知序学堂，在「学习任务」中查看。`
}

const reminderTimeFormat = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
})

export function formatReminderTime(remindedAt?: string, reminded?: string): string {
  if (remindedAt) {
    const parsed = new Date(remindedAt)
    if (!Number.isNaN(parsed.getTime())) return reminderTimeFormat.format(parsed)
  }
  return reminded || ''
}

export function learnerTasks(snapshot?: Snapshot | null, today = todayShanghai()) {
  const rows = (snapshot?.state.tasks || []).flatMap(task => {
    if (!snapshot || task.state === 'withdrawn' || !task.people.includes('me')) return []
    const { state, user } = snapshot
    const course = state.courses?.find(item => item.id === task.course)
    if (!course || !canLearn(course, user.dept)) return []
    const closed = !taskOpen(task)
    const done = taskDoneForPerson(state, task, 'me', today)
    const days = daysUntilDue(task.due, today)
    const pct = closed ? task.myTaskProgress || 0 : progress(state, course)
    const missed = !closed && days < 0 && !task.late && !done
    return [{
      task, course, closed, done, days, pct, missed,
      quizPending: Boolean(task.quizRevision && !closed && !done && !missed && pct === 100),
      label: closed ? '已结束' : done ? '已完成' : days < 0 ? `逾期 ${-days} 天` : days === 0 ? '今日截止' : `剩余 ${days} 天`,
      tone: closed ? 'neutral' : done ? 'success' : days < 0 ? 'danger' : days <= 3 ? 'amber' : '',
    }]
  }).sort((a, b) => a.days - b.days)
  return {
    待完成: rows.filter(row => !row.closed && !row.done && row.days >= 0),
    已逾期: rows.filter(row => !row.closed && !row.done && row.days < 0),
    已完成: rows.filter(row => !row.closed && row.done),
    已结束: rows.filter(row => row.closed),
  }
}

export function managedTaskRows(state: AcademyState, tasks: LearningTask[], today = todayShanghai()): ManagedTaskRow[] {
  const titles = new Map(state.courses?.map(course => [course.id, course.title]))
  return tasks.map(task => {
    const finished = task.people.filter(person => taskDoneForPerson(state, task, person, today)).length
    return {
      task, finished,
      courseTitle: titles.get(task.course) || task.courseTitle || '',
      phase: assignmentPhase(task, task.people.length, finished, today),
    }
  }).sort((a, b) => Number(taskOpen(b.task)) - Number(taskOpen(a.task)) || a.task.due.localeCompare(b.task.due))
}
