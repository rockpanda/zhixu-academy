import type { AcademyState, ChapterRecord, Course, LearningTask, Snapshot } from '../api/types.ts'
import { canLearn, fraction, hasActivity, managedCourse, record, todayShanghai } from './courses.ts'
import { daysUntilDue, taskDoneForPerson, taskOpen } from './tasks.ts'

export interface ReportFilters {
  reportDept: string
  reportCourse: string
  reportTask: string
  reportFrom: string
  reportTo: string
}

export type ReportTab = '部门汇总' | '课程明细' | '人员明细' | '章节明细'

export interface ReportMetricPair {
  p: [string, string, string]
  c: Course
  t: LearningTask
  done: boolean
}

export interface ReportItem {
  c: Course
  p: [string, string, string]
  pct: number
  sec: number
  started: boolean
}

export interface ReportChapterStat {
  course: string
  chapter: string
  started: number
  finished: number
}

export interface ReportDataset {
  cs: Course[]
  ps: [string, string, string][]
  pairs: ReportMetricPair[]
  metricPairs: ReportMetricPair[]
  optionalTask: boolean
  items: ReportItem[]
  chapters: ReportChapterStat[]
}

const shanghaiDayFormat = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

export function formatPercent(numerator: number, denominator: number): string {
  return denominator ? `${Math.round((100 * numerator) / denominator)}%` : '—'
}

export function reportableCourses(snapshot: Snapshot): Course[] {
  const { state, user } = snapshot
  const courses = state.courses || []
  if (state.reportCourses) {
    const allowed = new Set(state.reportCourses)
    return courses.filter(course => allowed.has(course.id))
  }
  const managedDepts = state.managedDepts?.length ? state.managedDepts : [user.dept]
  const grants = (state.grants || []).filter(grant => grant.permissions.includes('report.view'))
  if (!grants.length) {
    return courses.filter(
      course =>
        managedCourse(course, snapshot) ||
        managedDepts.includes(course.dept) ||
        managedDepts.includes(course.visible) ||
        canLearn(course, user.dept),
    )
  }
  return courses.filter(course =>
    grants.some(
      grant =>
        grant.scope === 'all' ||
        (grant.scope === 'department'
          ? managedDepts.includes(course.dept) || managedDepts.includes(course.visible) || canLearn(course, user.dept)
          : course.owner === 'me'),
    ),
  )
}

export function scopedReportPeople(snapshot: Snapshot): [string, string, string][] {
  const { state, people, user } = snapshot
  if (state.reportPeople) {
    const allowed = new Set(state.reportPeople)
    return people.filter(person => allowed.has(person[0]))
  }
  const managedDepts = state.managedDepts?.length ? state.managedDepts : [user.dept]
  const grants = (state.grants || []).filter(
    grant => grant.permissions.includes('report.view') || grant.permissions.includes('task.assign'),
  )
  if (!grants.length) return people.filter(person => managedDepts.includes(person[2]))
  return people.filter(person =>
    grants.some(
      grant =>
        grant.scope === 'all' ||
        (grant.scope === 'department' ? managedDepts.includes(person[2]) : person[0] === 'me'),
    ),
  )
}

export function computeReportData(
  snapshot: Snapshot,
  filters: ReportFilters,
  baseToday = todayShanghai(),
): ReportDataset {
  const { state } = snapshot
  const { reportCourse, reportDept, reportTask, reportFrom, reportTo } = filters
  const cs = reportableCourses(snapshot).filter(course => !reportCourse || course.id === reportCourse)
  const ps = scopedReportPeople(snapshot).filter(person => !reportDept || person[2] === reportDept)
  const inWindow = (date: string) => (!reportFrom || date >= reportFrom) && (!reportTo || date <= reportTo)

  const studyMark = (course: Course, chapterId: string, personId: string): ChapterRecord => {
    const mark = state.records?.[`${personId}:${course.id}:${chapterId}`] || {}
    if (!reportFrom && !reportTo) return mark
    if (!mark.updated) return {}
    return inWindow(shanghaiDayFormat.format(new Date(mark.updated * 1000))) ? mark : {}
  }

  const courseById = new Map((state.courses || []).map(course => [course.id, course]))
  const tasks = (state.tasks || []).filter(
    task =>
      task.state !== 'withdrawn' &&
      cs.some(course => course.id === task.course) &&
      (!reportTask || task.id === reportTask) &&
      inWindow(task.due),
  )

  const pairs: ReportMetricPair[] = []
  for (const task of tasks) {
    const course = courseById.get(task.course)
    if (!course) continue
    for (const person of ps) {
      if (!task.people.includes(person[0])) continue
      pairs.push({
        p: person,
        c: course,
        t: task,
        done: taskDoneForPerson(state, task, person[0], baseToday),
      })
    }
  }

  const items: ReportItem[] = []
  const chapters: ReportChapterStat[] = []
  for (const course of cs) {
    const counts = course.chapters.map(chapter => ({
      course: course.title,
      chapter: chapter.title,
      started: 0,
      finished: 0,
    }))
    for (const person of ps) {
      const assigned = pairs.some(pair => pair.p === person && pair.c === course)
      if (reportTask && !assigned) continue
      const marks = course.chapters.map(chapter => studyMark(course, chapter.id, person[0]))
      const started = marks.some(mark => Object.keys(mark).length > 0)
      for (let index = 0; index < marks.length; index++) {
        if (Object.keys(marks[index]).length > 0) counts[index].started++
        if (marks[index].done) counts[index].finished++
      }
      if (started || assigned) {
        const pct = course.chapters.length
          ? Math.floor(
              (100 *
                course.chapters.reduce(
                  (sum, chapter, index) => sum + fraction(course, chapter, marks[index]),
                  0,
                )) /
                course.chapters.length,
            )
          : 0
        const sec = marks.reduce((sum, mark) => sum + (mark.seconds || 0), 0)
        items.push({ c: course, p: person, pct, sec, started })
      }
    }
    chapters.push(...counts)
  }

  const optionalTask = Boolean(reportTask && tasks.some(task => task.required === false))
  const metricPairs = pairs.filter(pair => optionalTask || pair.t.required !== false)
  return { cs, ps, pairs, metricPairs, optionalTask, items, chapters }
}

export function reportDuration(items: { sec: number }[]): [number, string] {
  const seconds = items.reduce((total, item) => total + item.sec, 0)
  if (seconds < 60) return seconds ? [Math.round(seconds), '秒'] : [0, '分钟']
  if (seconds < 3600) return [Math.floor(seconds / 60), '分钟']
  return [Math.round(seconds / 360) / 10, '小时']
}

export function buildReportRows(
  data: ReportDataset,
  tab: ReportTab,
  baseToday = todayShanghai(),
): { heads: string[]; rows: (string | number)[][] } {
  const { cs, ps, items, metricPairs, optionalTask, chapters } = data
  if (tab === '章节明细') {
    return {
      heads: ['课程', '章节', '开始人数', '完成人数', '未完成人数', '未完成率'],
      rows: chapters.map(ch => [
        ch.course,
        ch.chapter,
        ch.started,
        ch.finished,
        ch.started - ch.finished,
        formatPercent(ch.started - ch.finished, ch.started),
      ]),
    }
  }
  if (tab === '课程明细') {
    return {
      heads: ['课程', '已开始人数', '完成人数', '课程完成率', '学习分钟'],
      rows: cs
        .filter(course => items.some(item => item.c === course))
        .map(course => {
          const matched = items.filter(item => item.c === course)
          const done = matched.filter(item => item.pct === 100).length
          const started = matched.filter(item => item.started).length
          return [
            course.title,
            started,
            done,
            formatPercent(done, started),
            Math.round(matched.reduce((sum, item) => sum + item.sec, 0) / 6) / 10,
          ]
        }),
    }
  }
  if (tab === '人员明细') {
    return {
      heads: ['姓名', '部门', '课程', '学习进度', optionalTask ? '任务完成 / 指派' : '必修任务完成 / 指派', '学习分钟'],
      rows: items.map(item => {
        const ts = metricPairs.filter(pair => pair.c === item.c && pair.p === item.p)
        return [
          item.p[1],
          item.p[2],
          item.c.title,
          `${item.pct}%`,
          ts.length ? `${ts.filter(pair => pair.done).length} / ${ts.length}` : '选修',
          Math.round(item.sec / 6) / 10,
        ]
      }),
    }
  }
  const depts = [...new Set(ps.map(person => person[2]))]
  return {
    heads: ['部门', '指派人次', '完成人次', optionalTask ? '任务完成率' : '必修完成率', '逾期未完成人次'],
    rows: depts.map(dept => {
      const ts = metricPairs.filter(pair => pair.p[2] === dept)
      const done = ts.filter(pair => pair.done).length
      const overdue = ts.filter(pair => !pair.done && taskOpen(pair.t) && daysUntilDue(pair.t.due, baseToday) < 0).length
      return [dept, ts.length, done, formatPercent(done, ts.length), overdue]
    }),
  }
}

export function homeStudyParts(state: AcademyState, visibleCourses: Course[]): [string, string] {
  const seconds = visibleCourses.reduce(
    (sum, course) => sum + course.chapters.reduce((s, ch) => s + (record(state, course, ch).seconds || 0), 0),
    0,
  )
  if (seconds < 60) return ['0', '分钟']
  if (seconds < 3600) return [String(Math.round(seconds / 60)), '分钟']
  return [String(Math.round(seconds / 360) / 10), '小时']
}

export function featuredCourses(visibleCourses: Course[], featuredConfigured = false): Course[] {
  const chosen = visibleCourses.filter(course => course.featured === true)
  if (featuredConfigured || chosen.length) return chosen
  return ['cloud', 'ai', 'team']
    .map(id => visibleCourses.find(course => course.id === id))
    .filter((course): course is Course => Boolean(course))
}

export function recommendedCourses(
  state: AcademyState,
  visibleCourses: Course[],
  featuredIds: Set<string>,
  category: string,
): Course[] {
  const fav = new Set(state.fav || [])
  const started = new Set(visibleCourses.filter(course => hasActivity(state, course)).map(course => course.id))
  const interests = new Set(
    visibleCourses
      .filter(course => fav.has(course.id) || started.has(course.id))
      .map(course => course.category),
  )
  const candidates = visibleCourses
    .filter(course => category === '全部' || course.category === category)
    .sort((a, b) => Number(interests.has(b.category)) - Number(interests.has(a.category)) || b.date.localeCompare(a.date))
  const pinned = candidates.filter(course => course.recommendationPinned)
  const unpinned = candidates.filter(course => !course.recommendationPinned)
  const fresh = unpinned.filter(course => !featuredIds.has(course.id) && !started.has(course.id))
  return [...pinned, ...(fresh.length ? fresh : unpinned.filter(course => featuredIds.has(course.id)))].slice(0, 3)
}


export function courseVideoLengthLabel(course: Course): string {
  const seconds = course.chapters.filter(ch => ch.kind === 'video').reduce((sum, ch) => sum + (ch.duration || 0), 0)
  if (!seconds) return ''
  return seconds < 60 ? `${Math.round(seconds)} 秒` : `${Math.round(seconds / 60)} 分钟`
}

export function shownRoles(roles: string[] = []): string[] {
  const clean = roles.filter(Boolean)
  const duties = clean.filter(role => role !== '普通用户')
  return duties.length ? duties : ['普通用户']
}

// Count chapter completions only within the report's authorized learner/course pairs.
export function completionTrend(state: Snapshot['state'], items: ReportItem[], days: number, today = todayShanghai()) {
  const end = Date.parse(today + 'T00:00:00Z')
  const counts = new Map<string, number>()
  for (let i = days - 1; i >= 0; i--) {
    counts.set(new Date(end - i * 86400000).toISOString().slice(0, 10), 0)
  }
  for (const { c, p } of items) {
    for (const chapter of c.chapters) {
      const mark = state.records?.[`${p[0]}:${c.id}:${chapter.id}`]
      if (mark?.done && mark.completedAt && counts.has(mark.completedAt)) {
        counts.set(mark.completedAt, counts.get(mark.completedAt)! + 1)
      }
    }
  }
  return Array.from(counts, ([date, count]) => ({ date, count }))
}
