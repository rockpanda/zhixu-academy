import type { AcademyState, Chapter, ChapterRecord, Course, LearningTask, Snapshot } from '../api/types.ts'

export function canLearn(course: Course, dept: string) {
  return course.status === '已发布' && (course.visible === '全公司' || course.visible === dept)
}
export function managedCourse(course: Pick<Course,'owner'|'dept'>, snapshot: Snapshot, permission?: string) {
  const depts = snapshot.state.managedDepts?.length ? snapshot.state.managedDepts : [snapshot.user.dept]
  return (snapshot.state.grants || []).some(grant =>
    (permission ? grant.permissions.includes(permission) : grant.permissions.some(item => item === 'course.edit' || item === 'course.publish')) &&
    (grant.scope === 'all' || (grant.scope === 'department' ? depts.includes(course.dept) : course.owner === 'me')))
}
export function record(state: AcademyState, course: Course, chapter: Chapter, person = 'me'): ChapterRecord {
  return state.records?.[`${person}:${course.id}:${chapter.id}`] || {}
}
/** Resume the most recently studied unfinished chapter, then follow catalog order. */
export function resumeChapter(state: AcademyState, course: Course) {
  let next: Chapter | undefined
  let latest = -1
  for (const chapter of course.chapters) {
    const mark = record(state, course, chapter)
    if (!mark.done && (mark.updated || 0) > latest) {
      next = chapter
      latest = mark.updated || 0
    }
  }
  return next || course.chapters[0]
}
export function fraction(course: Course, chapter: Chapter, mark: ChapterRecord) {
  if (mark.done) return 1
  if (chapter.kind === 'video') return Math.min(.99, (mark.ranges || []).reduce((sum, [start,end]) => sum + end - start, 0) / (mark.duration || chapter.duration || 1))
  return Math.min(.99, (mark.times || []).reduce((sum, seconds) => sum + Math.min(1, seconds / (course.dwell || 1)), 0) / Math.max(1, chapter.slides?.length || 0))
}
export function progress(state: AcademyState, course: Course, person = 'me') {
  return course.chapters.length ? Math.floor(100 * course.chapters.reduce((sum, chapter) => sum + fraction(course, chapter, record(state, course, chapter, person)), 0) / course.chapters.length) : 0
}
export function hasActivity(state: AcademyState, course: Course) {
  return course.chapters.some(chapter => { const mark = record(state, course, chapter); return Boolean((mark.seconds || 0) > 0 || (mark.position || 0) > 0 || (mark.page || 0) > 0 || fraction(course, chapter, mark) > 0) })
}
export function todayShanghai() { return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit' }).format(new Date()) }
export function taskDone(state: AcademyState, course: Course, task: LearningTask) {
  if (task.completedPeople) return task.completedPeople.includes('me')
  if (progress(state, course) < 100) return false
  const last = course.chapters.map(chapter => record(state, course, chapter).completedAt || todayShanghai()).sort().at(-1) || todayShanghai()
  return Boolean(task.late || last <= task.due)
}
export function courseTask(state: AcademyState, course: Course, requiredOnly = false) {
  const tasks = (state.tasks || []).filter(task => (!task.state || task.state === 'active') && task.course === course.id && task.people.includes('me') && (!requiredOnly || task.required !== false)).sort((a,b) => a.due.localeCompare(b.due))
  return tasks.find(task => !taskDone(state, course, task)) || tasks[0]
}
export function learningStatus(state: AcademyState, course: Course) { return progress(state, course) === 100 ? '已完成' : hasActivity(state, course) ? '进行中' : '未开始' }
export interface CourseFilters { query: string; category: string; tag: string; dept: string; required: string; status: string; sort: string }
export function filterCourses(snapshot: Snapshot, filters: CourseFilters) {
  const state = snapshot.state, query = filters.query.trim().toLowerCase()
  const courses = (state.courses || []).filter(course => canLearn(course,snapshot.user.dept) &&
    (!query || [course.title,course.author,course.category,...course.tags || []].some(value => value.toLowerCase().includes(query))) &&
    (!filters.category || course.category === filters.category) && (!filters.tag || course.tags?.includes(filters.tag)) &&
    (!filters.dept || course.dept === filters.dept) && (!filters.required || (courseTask(state,course,true) ? '必修' : '选修') === filters.required) &&
    (!filters.status || learningStatus(state,course) === filters.status))
  const started = (course: Course) => state.courseStats?.[course.id]?.started ?? snapshot.people.filter(([person]) => course.chapters.some(chapter => Object.keys(record(state,course,chapter,person)).length)).length
  const rate = (course: Course) => (state.courseStats?.[course.id]?.finished ?? snapshot.people.filter(([person]) => progress(state,course,person) === 100).length) / Math.max(1, started(course))
  return courses.sort((a,b) => filters.sort === '最热学习' ? started(b)-started(a) : filters.sort === '完成率' ? rate(b)-rate(a) : b.date.localeCompare(a.date))
}
export function catalogCounts(state: AcademyState, kind: 'category'|'tag', names: string[]) {
  const counts = new Map<string,number>()
  const values = (course: Course) => kind === 'category' ? [course.category] : course.tags || []
  for (const course of state.courses || []) {
    const draft = state.edits?.[course.id]
    for (const name of new Set([...values(course), ...(draft ? values(draft) : [])])) counts.set(name,(counts.get(name)||0)+1)
  }
  return names.map(name => ({name, count:counts.get(name)||0}))
}
export function coverSources(state: AcademyState, course: Course) {
  const video = course.chapters.find(chapter => chapter.kind === 'video')
  const slides = course.chapters.find(chapter => chapter.kind === 'slides' && chapter.asset)
  const sources: string[] = []
  const cover = course.cover || video?.poster
  if (cover) sources.push(`/api/media/${encodeURIComponent(cover)}`)
  if (video?.src && /^assets\/[a-z-]+\.webm$/.test(video.src)) sources.push('/'+video.src.replace(/\.webm$/,'.jpg'))
  if (video?.asset && state.renditions?.[video.asset]?.kind === 'video') sources.push(`/api/stream/${encodeURIComponent(video.asset)}/poster.jpg`)
  if (slides?.asset && state.renditions?.[slides.asset]?.kind === 'slides' && (state.renditions[slides.asset].pages || 0)>0) sources.push(`/api/stream/${encodeURIComponent(slides.asset)}/page-1.jpg`)
  return sources
}
