import type { AcademyState, Chapter, ChapterRecord, Course, LessonNote } from '../api/types.ts'

export interface StudyTarget {
  course: string
  chapter: string
  version: number
}

export interface StudyProgressPayload extends StudyTarget {
  record: ChapterRecord
}

export interface StudyTransport {
  startStudy: (payload: StudyTarget) => Promise<{ ok: boolean }>
  saveProgress: (payload: StudyProgressPayload) => Promise<{ record: ChapterRecord }>
}

export interface StudyClock {
  ready: boolean
  waiting: boolean
  blocked: boolean
}

export interface ActiveStudySession extends StudyTarget {
  clock: StudyClock
  readRecord: () => ChapterRecord
  onConfirmed: (record: ChapterRecord) => void
  retryStart: () => void
}

export interface StudyCoordinatorCallbacks {
  onError?: (message: string, retryable: boolean) => void
  onRecovered?: () => void
}

const REJECTED_STATUSES = new Set([400, 401, 403, 404, 409])

function errorStatus(error: unknown): number | undefined {
  if (typeof error === 'object' && error !== null && 'status' in error) {
    const status = (error as { status?: unknown }).status
    return typeof status === 'number' ? status : undefined
  }
  return undefined
}

function errorMessage(error: unknown): string {
  return error instanceof Error && error.message ? error.message : '学习进度保存失败，请重试。'
}

export function isRejectedStudyStatus(error: unknown): boolean {
  const status = errorStatus(error)
  return status !== undefined && REJECTED_STATUSES.has(status)
}

// Route params can already refer to the destination during teardown.
export function cacheStudyRecord(state: Pick<AcademyState, 'courses' | 'records' | 'touch'>, target: StudyTarget, mark: ChapterRecord) {
  const course = state.courses?.find(item => item.id === target.course)
  if (!course || (course.version ?? 0) !== target.version || !course.chapters.some(ch => ch.id === target.chapter)) return
  const key = `me:${target.course}:${target.chapter}`
  const previous = state.records?.[key]
  const saved = cloneChapterRecord(mark)
  if ((mark.seconds || 0) > (previous?.seconds || 0)) {
    saved.updated = Date.now() / 1000
    state.touch = { ...state.touch, [target.course]: saved.updated }
  } else if (previous?.updated) {
    saved.updated = previous.updated
  }
  state.records = { ...state.records, [key]: saved }
}

export function videoProgressChanged(previous: ChapterRecord, current: ChapterRecord) {
  return Math.abs((previous.position ?? 0) - (current.position ?? 0)) > 0.001
    || (previous.seconds ?? 0) !== (current.seconds ?? 0)
}

export function cloneChapterRecord(record: ChapterRecord): ChapterRecord {
  return {
    ...record,
    ranges: record.ranges ? record.ranges.map(([start, end]) => [start, end] as [number, number]) : undefined,
    times: record.times ? [...record.times] : undefined,
  }
}

export function mergeRanges(ranges: [number, number][], start: number, end: number): [number, number][] {
  if (!(end > start)) return ranges.map(([a, b]) => [a, b])
  const sorted = [...ranges, [start, end] as [number, number]].sort((a, b) => a[0] - b[0])
  const merged: [number, number][] = []
  for (const [a, b] of sorted) {
    const tail = merged[merged.length - 1]
    if (tail && a <= tail[1] + 0.05) tail[1] = Math.max(tail[1], b)
    else merged.push([a, b])
  }
  return merged
}

export function qualifiesChapter(course: Course, chapter: Chapter, mark: ChapterRecord): boolean {
  if (chapter.kind === 'video') {
    const duration = mark.duration || chapter.duration || 0
    if (!(duration > 0)) return false
    const watched = (mark.ranges || []).reduce((sum, [start, end]) => sum + Math.max(0, end - start), 0)
    return watched >= duration * course.threshold / 100
  }
  const slides = chapter.slides || []
  return slides.length > 0 && slides.every((_, index) => (mark.times?.[index] || 0) >= course.dwell)
}

export function formatVideoTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00'
  const total = Math.floor(seconds)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const secs = total % 60
  const mmss = `${minutes}:${String(secs).padStart(2, '0')}`
  return hours ? `${hours}:${mmss.padStart(5, '0')}` : mmss
}

export function selectVideoSource(chapter: Chapter, quality: string, canPlayHls: boolean): string {
  if (chapter.asset) {
    const asset = encodeURIComponent(chapter.asset)
    if (!quality || quality === 'original') return `/api/media/${asset}`
    if (quality === 'auto') return `/api/stream/${asset}/${canPlayHls ? 'master.m3u8' : 'standard.mp4'}`
    return `/api/stream/${asset}/${quality}.mp4`
  }
  return chapter.src ? `/${chapter.src.replace(/^\/+/, '')}` : ''
}

export function notesForChapter(state: Pick<AcademyState, 'notes' | 'noteSavedAt'>, courseId: string, chapterId: string): LessonNote[] {
  const key = `${courseId}:${chapterId}`
  const notes = state.notes?.[key]
  if (Array.isArray(notes)) return notes
  if (typeof notes === 'string' && notes.trim()) {
    return [{ id: 'legacy', value: notes, savedAt: state.noteSavedAt?.[key] }]
  }
  return []
}

const noteTimeFormat = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: 'numeric',
  day: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
  timeZone: 'Asia/Shanghai',
})

export function formatNoteTime(savedAt?: string): string {
  if (!savedAt) return '历史笔记'
  const parsed = new Date(savedAt)
  return Number.isNaN(parsed.getTime()) ? '历史笔记' : noteTimeFormat.format(parsed)
}

export function createStudyCoordinator(transport: StudyTransport, callbacks: StudyCoordinatorCallbacks = {}) {
  let queue: Promise<void> = Promise.resolve()
  const pending = new Map<string, StudyProgressPayload>()
  let active: ActiveStudySession | null = null

  function notifyError(error: unknown, retryable: boolean) {
    const suffix = retryable ? ' 连接恢复后会在本页重试。' : ''
    callbacks.onError?.(`${errorMessage(error)}${suffix}`, retryable)
  }

  function begin(
    target: StudyTarget,
    readRecord: () => ChapterRecord,
    onConfirmed: (record: ChapterRecord) => void,
  ): ActiveStudySession {
    const clock: StudyClock = { ready: false, waiting: false, blocked: false }
    const start = () => {
      if (clock.waiting || clock.ready || clock.blocked) return
      clock.waiting = true
      queue = queue.then(async () => {
        if (active !== session) {
          clock.waiting = false
          return
        }
        try {
          await transport.startStudy({
            course: target.course,
            chapter: target.chapter,
            version: target.version,
          })
          clock.ready = true
          callbacks.onRecovered?.()
        } catch (error) {
          clock.blocked = isRejectedStudyStatus(error)
          notifyError(error, !clock.blocked)
        } finally {
          clock.waiting = false
        }
      })
    }

    const session: ActiveStudySession = {
      ...target,
      clock,
      readRecord,
      onConfirmed,
      retryStart: start,
    }
    active = session
    start()
    return session
  }

  function flush(): Promise<void> {
    // Preserve sequential chapter flush ordering before any new chapter's study-start.
    const batch = [...pending]
    queue = queue.then(async () => {
      for (const [key, payload] of batch) {
        if (pending.get(key) !== payload) continue
        try {
          const { record } = await transport.saveProgress(payload)
          if (pending.get(key) === payload) pending.delete(key)
          if (
            active &&
            active.course === payload.course &&
            active.chapter === payload.chapter &&
            active.version === payload.version
          ) {
            active.onConfirmed(record)
          }
          callbacks.onRecovered?.()
        } catch (error) {
          const rejected = isRejectedStudyStatus(error)
          if (rejected && pending.get(key) === payload) pending.delete(key)
          notifyError(error, !rejected)
        }
      }
    })
    return queue
  }

  function queueWrite(session?: ActiveStudySession): Promise<void> {
    const current = session || active
    if (!current || !current.clock.ready) return Promise.resolve()
    const key = `${current.course}:${current.chapter}`
    pending.set(key, {
      course: current.course,
      chapter: current.chapter,
      version: current.version,
      record: cloneChapterRecord(current.readRecord()),
    })
    return flush()
  }

  function retry(): void {
    active?.retryStart()
    if (pending.size) void flush()
  }

  function end(session: ActiveStudySession): void {
    if (active === session) active = null
  }

  function pendingCount(): number {
    return pending.size
  }

  function currentSession(): ActiveStudySession | null {
    return active
  }

  return {
    begin,
    queueWrite,
    flush,
    retry,
    end,
    pendingCount,
    currentSession,
  }
}

let activeFlusher: (() => Promise<boolean>) | null = null

export function registerStudyLogoutFlusher(flusher: (() => Promise<boolean>) | null): void {
  activeFlusher = flusher
}

export async function flushStudyBeforeLogout(): Promise<boolean> {
  return activeFlusher ? activeFlusher() : true
}
