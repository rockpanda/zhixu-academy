import assert from 'node:assert/strict'
import test from 'node:test'
import { resumeChapter } from '../src/domain/courses.ts'
import { academyApi, ApiError } from '../src/api/client.ts'
import type { ChapterRecord, Course } from '../src/api/types.ts'
import {
  createStudyCoordinator,
  cacheStudyRecord,
  videoProgressChanged,
  formatNoteTime,
  formatVideoTime,
  mergeRanges,
  notesForChapter,
  qualifiesChapter,
  selectVideoSource,
} from '../src/domain/study.ts'

const sampleCourse: Course = {
  id: 'c1',
  title: '学习课程',
  author: '讲师',
  dept: '培训中心',
  category: '通用',
  intro: '介绍',
  status: '已发布',
  visible: '全公司',
  owner: 'me',
  date: '2026-12-19',
  revision: 1,
  version: 2,
  chapters: [
    { id: 'v1', kind: 'video', title: '视频章节', duration: 100, asset: 'asset-v1' },
    { id: 's1', kind: 'slides', title: '课件章节', slides: [['第一页'], ['第二页']] },
  ],
  threshold: 90,
  dwell: 3,
}

test('mergeRanges merges contiguous or overlapping watch intervals', () => {
  assert.deepEqual(mergeRanges([[0, 10], [15, 20]], 10.04, 15.02), [[0, 20]])
  assert.deepEqual(mergeRanges([[0, 10]], 12, 18), [[0, 10], [12, 18]])
  assert.deepEqual(mergeRanges([[0, 10]], 10, 10), [[0, 10]])
})

test('qualifiesChapter enforces video threshold and per-slide dwell time', () => {
  const video = sampleCourse.chapters[0]
  assert.equal(qualifiesChapter(sampleCourse, video, { ranges: [[0, 89]], duration: 100 }), false)
  assert.equal(qualifiesChapter(sampleCourse, video, { ranges: [[0, 45], [50, 95]], duration: 100 }), true)

  const slides = sampleCourse.chapters[1]
  assert.equal(qualifiesChapter(sampleCourse, slides, { times: [3, 2.9] }), false)
  assert.equal(qualifiesChapter(sampleCourse, slides, { times: [3, 3.1] }), true)
})

test('video source selection, time formatting and note normalization match legacy contract', () => {
  const video = sampleCourse.chapters[0]
  assert.equal(selectVideoSource(video, 'original', true), '/api/media/asset-v1')
  assert.equal(selectVideoSource(video, 'auto', true), '/api/stream/asset-v1/master.m3u8')
  assert.equal(selectVideoSource(video, 'auto', false), '/api/stream/asset-v1/standard.mp4')
  assert.equal(selectVideoSource(video, 'high', false), '/api/stream/asset-v1/high.mp4')
  assert.equal(formatVideoTime(65), '1:05')
  assert.equal(formatVideoTime(3665), '1:01:05')

  assert.deepEqual(
    notesForChapter({ notes: { 'c1:v1': '旧版笔记' }, noteSavedAt: { 'c1:v1': '2026-12-19T08:00:00Z' } }, 'c1', 'v1'),
    [{ id: 'legacy', value: '旧版笔记', savedAt: '2026-12-19T08:00:00Z' }],
  )
  assert.equal(formatNoteTime(), '历史笔记')
  assert.match(formatNoteTime('2026-12-19T08:30:00Z'), /2026\/12\/19/)
})

test('study coordinator retries failed start/progress in order and supersedes stale queued writes', async () => {
  let starts = 0
  let writes = 0
  let confirmedSeconds = 0
  const errors: string[] = []
  const mark: ChapterRecord = { seconds: 2 }

  const coordinator = createStudyCoordinator(
    {
      async startStudy() {
        if (++starts === 1) throw new Error('offline')
        return { ok: true }
      },
      async saveProgress(payload) {
        if (++writes === 1) throw new Error('offline')
        return { record: { ...payload.record, done: true, completedAt: '2026-12-19' } }
      },
    },
    { onError: msg => errors.push(msg) },
  )

  const session = coordinator.begin({ course: 'c1', chapter: 'v1', version: 2 }, () => mark, r => {
    confirmedSeconds = r.seconds || 0
  })

  await coordinator.flush()
  assert.equal(session.clock.ready, false)
  assert.equal(errors.length, 1)

  coordinator.queueWrite(session)
  assert.equal(coordinator.pendingCount(), 0)

  coordinator.retry()
  await coordinator.flush()
  assert.equal(session.clock.ready, true)
  assert.equal(writes, 0)

  await coordinator.queueWrite(session)
  assert.equal(writes, 1)
  assert.equal(confirmedSeconds, 0)
  assert.equal(coordinator.pendingCount(), 1)

  mark.seconds = 8
  await coordinator.queueWrite(session)
  assert.equal(writes, 2)
  assert.equal(confirmedSeconds, 8)
  assert.equal(coordinator.pendingCount(), 0)
})

test('study coordinator drops 4xx rejected writes and prevents chapter switch out-of-order clock', async () => {
  const sequence: string[] = []
  let confirmations = 0
  const markA: ChapterRecord = { seconds: 4 }
  const markB: ChapterRecord = { seconds: 1 }

  const coordinator = createStudyCoordinator({
    async startStudy(payload) {
      sequence.push(`start:${payload.chapter}`)
      return { ok: true }
    },
    async saveProgress(payload) {
      sequence.push(`progress:${payload.chapter}:${payload.record.seconds}`)
      if (payload.chapter === 'v1' && payload.record.seconds === 99) {
        throw new ApiError('章节已切换', 409)
      }
      return { record: payload.record }
    },
  })

  const s1 = coordinator.begin({ course: 'c1', chapter: 'v1', version: 2 }, () => markA, () => {
    confirmations++
  })
  await coordinator.flush()

  // Simulate chapter switch: flush s1 before starting s2.
  coordinator.queueWrite(s1)
  coordinator.end(s1)
  const s2 = coordinator.begin({ course: 'c1', chapter: 's1', version: 2 }, () => markB, () => {
    confirmations++
  })
  await coordinator.flush()

  assert.deepEqual(sequence, ['start:v1', 'progress:v1:4', 'start:s1'])
  assert.equal(confirmations, 0)

  // A 409 rejection must clear pending without retrying forever or confirming completion.
  markB.seconds = 99
  const s3 = coordinator.begin({ course: 'c1', chapter: 'v1', version: 2 }, () => markB, () => {
    confirmations++
  })
  await coordinator.flush()
  coordinator.queueWrite(s3)
  await coordinator.flush()
  await coordinator.flush()
  assert.equal(coordinator.pendingCount(), 0)
  assert.equal(confirmations, 0)
})

test('study and note API methods target expected endpoints with keepalive on progress', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ ok: true }))
  await academyApi.startStudy({ course: 'c1', chapter: 'v1', version: 2 })
  await academyApi.saveProgress({ course: 'c1', chapter: 'v1', version: 2, record: { seconds: 5 } })
  await academyApi.saveNote({ course: 'c1', chapter: 'v1', value: '要点', requestId: 'req-1' })

  assert.equal(fetch.mock.calls[0].arguments[0], '/api/study-start')
  assert.equal(fetch.mock.calls[1].arguments[0], '/api/progress')
  assert.equal(fetch.mock.calls[1].arguments[1].keepalive, true)
  assert.equal(fetch.mock.calls[2].arguments[0], '/api/note')
})

test('leaving a lesson updates the shared resume record for the original session only', () => {
  const target = { course: 'c1', chapter: 'v1', version: 2 }
  const state = { courses: [sampleCourse], records: {
    'me:c1:v1': { position: 41.78 },
    'me:c1:s1': { page: 1 },
  } }
  const live: ChapterRecord = { position: 61.68, seconds: 70, ranges: [[0, 61.68]] }
  cacheStudyRecord(state, target, live)
  const saved = state.records['me:c1:v1']
  assert.equal(saved.position, 61.68)
  live.ranges![0][1] = 90
  assert.deepEqual((saved as ChapterRecord).ranges, [[0, 61.68]])
  assert.deepEqual(state.records['me:c1:s1'], { page: 1 })
  cacheStudyRecord(state, { ...target, version: 1 }, { position: 41.78 })
  assert.equal(state.records['me:c1:v1'].position, 61.68)
})

test('idle video and metadata do not overwrite a newer checkpoint, deliberate rewind still saves', () => {
  const previous = { position: 61.687409, seconds: 70 }
  assert.equal(videoProgressChanged({}, { duration: 2153, position: 0 }), false)
  assert.equal(videoProgressChanged(previous, { ...previous, position: 61.687408 }), false)
  assert.equal(videoProgressChanged(previous, { ...previous, position: 21 }), true)
  assert.equal(videoProgressChanged(previous, { ...previous, seconds: 71 }), true)
})

test('home and detail resume the latest unfinished chapter and keep the order on idle writes', () => {
  const state = { courses: [sampleCourse], permissions: [], notices: [], touch: { c1: 20, c2: 30 },
    records: { 'me:c1:v1': { seconds: 5, updated: 20 } } }
  const target = { course: 'c1', chapter: 's1', version: 2 }
  assert.equal(resumeChapter(state, sampleCourse)?.id, 'v1')
  cacheStudyRecord(state, target, { seconds: 3, page: 1 })
  const last = state.touch.c1
  assert.ok(last > state.touch.c2)
  assert.equal(resumeChapter(state, sampleCourse)?.id, 's1')
  cacheStudyRecord(state, target, { seconds: 3, page: 1 })
  assert.equal(state.touch.c1, last)
  cacheStudyRecord(state, target, { seconds: 3, done: true })
  assert.equal(resumeChapter(state, sampleCourse)?.id, 'v1')
})
