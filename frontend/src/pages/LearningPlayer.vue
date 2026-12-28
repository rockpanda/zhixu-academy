<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { academyApi } from '../api/client'
import type { ChapterRecord, LessonNote } from '../api/types'
import { resumeChapter, canLearn, fraction, progress, record } from '../domain/courses'
import {
  cacheStudyRecord,
  cloneChapterRecord,
  videoProgressChanged,
  createStudyCoordinator,
  mergeRanges,
  notesForChapter,
  qualifiesChapter,
  registerStudyLogoutFlusher,
  type ActiveStudySession,
} from '../domain/study'
import { useSessionStore } from '../stores/session'
import EmptyState from '../components/EmptyState.vue'
import LearningTools from '../components/LearningTools.vue'
import PageHeader from '../components/PageHeader.vue'
import QuizDialog from '../components/QuizDialog.vue'
import SlidePlayerStage from '../components/SlidePlayerStage.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiIcon from '../components/UiIcon.vue'
import VideoPlayerStage from '../components/VideoPlayerStage.vue'

const route = useRoute()
const session = useSessionStore()
const snapshot = computed(() => session.snapshot)

const course = computed(() => {
  const id = String(route.params.id || '')
  return snapshot.value?.state.courses?.find(item => item.id === id)
})

const visible = computed(() => Boolean(course.value && snapshot.value && canLearn(course.value, snapshot.value.user.dept)))

const chapter = computed(() => {
  if (!course.value || !snapshot.value || !visible.value) return undefined
  const requested = route.params.chapter ? String(route.params.chapter) : ''
  if (requested) return course.value.chapters.find(item => item.id === requested)
  return resumeChapter(snapshot.value.state, course.value)
})

const chapterIndex = computed(() => (course.value && chapter.value ? course.value.chapters.indexOf(chapter.value) : -1))
const nextChapter = computed(() =>
  course.value && chapterIndex.value >= 0 && chapterIndex.value < course.value.chapters.length - 1
    ? course.value.chapters[chapterIndex.value + 1]
    : undefined,
)

const liveMark = ref<ChapterRecord>({})
const catalogExpanded = ref(false)
const showQuiz = ref(false)
const syncError = ref('')
const completionNotice = ref('')
const videoStageRef = ref<InstanceType<typeof VideoPlayerStage> | null>(null)

let lastErrorAt = 0
let activeSession: ActiveStudySession | null = null
let videoCheckpoint: ChapterRecord | null = null
let wall = performance.now()
let lastPageTime = performance.now()
let hasWrites = false
let lastWrite = 0
let prevVideoTime: number | null = null
let completionSent = false
let tickTimer: number | undefined
let retryTimer: number | undefined

const studyCoordinator = createStudyCoordinator(academyApi, {
  onError(message, retryable) {
    const now = Date.now()
    if (now - lastErrorAt < 12000 && retryable) return
    lastErrorAt = now
    syncError.value = message
  },
  onRecovered() {
    syncError.value = ''
  },
})

const activeRecordKey = computed(() => (course.value && chapter.value ? `me:${course.value.id}:${chapter.value.id}` : ''))

const effectiveState = computed(() => {
  if (!snapshot.value) return undefined
  if (!activeRecordKey.value) return snapshot.value.state
  return {
    ...snapshot.value.state,
    records: {
      ...(snapshot.value.state.records || {}),
      [activeRecordKey.value]: liveMark.value,
    },
  }
})

const coursePercent = computed(() =>
  course.value && effectiveState.value ? progress(effectiveState.value, course.value) : 0,
)

const chapterPercent = computed(() =>
  course.value && chapter.value ? Math.floor(100 * fraction(course.value, chapter.value, liveMark.value)) : 0,
)

const readPagesCount = computed(() => {
  if (!course.value || !chapter.value || chapter.value.kind !== 'slides') return 0
  const dwell = course.value.dwell || 0
  return (liveMark.value.times || []).filter(seconds => seconds >= dwell).length
})

function saveProgress() {
  if (!activeSession?.clock.ready || !snapshot.value) return
  lastWrite = performance.now()
  const mark = liveMark.value
  if (videoCheckpoint) {
    // Opening a paused player must never write an old resume point back.
    if (!videoProgressChanged(videoCheckpoint, mark)) {
      if (studyCoordinator.pendingCount()) void studyCoordinator.flush()
      return
    }
    videoCheckpoint = { position: mark.position, seconds: mark.seconds }
  }
  cacheStudyRecord(snapshot.value.state, activeSession, mark)
  hasWrites = true
  void studyCoordinator.queueWrite(activeSession)
}

function checkCompletion() {
  if (!course.value || !chapter.value) return
  if (!liveMark.value.done && !completionSent && qualifiesChapter(course.value, chapter.value, liveMark.value)) {
    completionSent = true
    saveProgress()
  }
}

function confirmCompletion(serverRecord: ChapterRecord) {
  if (!activeSession || liveMark.value.done) return
  completionSent = false
  if (!serverRecord.done) return
  liveMark.value = {
    ...liveMark.value,
    done: true,
    completedAt: serverRecord.completedAt,
  }
  if (snapshot.value) cacheStudyRecord(snapshot.value.state, activeSession, liveMark.value)
  completionNotice.value =
    coursePercent.value === 100 ? '课程已完成，学习任务与报表已更新' : '本章节已完成'
}

function tick() {
  if (!activeSession) return
  const nowPerf = performance.now()
  if (!activeSession.clock.ready) {
    wall = nowPerf
    lastPageTime = nowPerf
    prevVideoTime = null
    return
  }

  if (videoCheckpoint) {
    const state = videoStageRef.value?.snapshotState()
    if (state && Number.isFinite(state.currentTime)) {
      const now = state.currentTime
      const dt = (nowPerf - wall) / 1000
      const delta = prevVideoTime === null ? 0 : now - prevVideoTime
      if (
        !document.hidden &&
        !state.seeking &&
        delta > 0 &&
        delta <= Math.min(5, dt * state.playbackRate + 0.45) &&
        prevVideoTime !== null
      ) {
        liveMark.value.ranges = mergeRanges(liveMark.value.ranges || [], prevVideoTime, now)
        liveMark.value.seconds = (liveMark.value.seconds || 0) + Math.min(dt, delta / (state.playbackRate || 1))
      }
      if (state.readyState > 0 && !state.seeking) liveMark.value.position = now
      if (Number.isFinite(state.duration) && state.duration > 0) liveMark.value.duration = state.duration
      prevVideoTime = now
      wall = nowPerf
    }
  } else {
    const dt = (nowPerf - lastPageTime) / 1000
    lastPageTime = nowPerf
    const modalOpen = Boolean(document.querySelector('dialog[open]'))
    if (!document.hidden && dt >= 0 && dt < 2.5 && !modalOpen) {
      const pageIndex = liveMark.value.page || 0
      const times = [...(liveMark.value.times || [])]
      times[pageIndex] = (times[pageIndex] || 0) + dt
      liveMark.value.times = times
      liveMark.value.seconds = (liveMark.value.seconds || 0) + dt
    }
  }

  if (course.value?.id === activeSession.course && chapter.value?.id === activeSession.chapter) checkCompletion()
  if (nowPerf - lastWrite > 15000) saveProgress()
}

function handleSlidePageChange(nextPage: number) {
  if (!chapter.value || chapter.value.kind !== 'slides') return
  const total = chapter.value.slides?.length || 0
  if (!total) return
  tick()
  liveMark.value.page = Math.max(0, Math.min(nextPage, total - 1))
  lastPageTime = performance.now()
  saveProgress()
  checkCompletion()
}

function handleVideoSeeking() {
  prevVideoTime = null
  wall = performance.now()
}

function handleVideoSeeked(currentTime: number) {
  prevVideoTime = currentTime
  wall = performance.now()
}

function handleVideoPlay(currentTime: number) {
  prevVideoTime = currentTime
  wall = performance.now()
}

function handleVideoMetadata(duration: number) {
  prevVideoTime = null
  liveMark.value.duration = duration
  wall = performance.now()
}

function handlePageHide() {
  tick()
  saveProgress()
  prevVideoTime = null
  lastPageTime = performance.now()
}

function handleOnline() {
  studyCoordinator.retry()
}

function handleNoteSaved(payload: { key: string; note: LessonNote }) {
  if (!snapshot.value) return
  const [courseId, chapterId] = payload.key.split(':')
  const existing = notesForChapter(snapshot.value.state, courseId, chapterId).filter(item => item.id !== payload.note.id)
  snapshot.value.state.notes = {
    ...(snapshot.value.state.notes || {}),
    [payload.key]: [payload.note, ...existing],
  }
}

function teardownSession() {
  if (!activeSession) return
  tick()
  saveProgress()
  studyCoordinator.end(activeSession)
  activeSession = null
}

watch(
  () => (course.value && chapter.value ? `${course.value.id}:${chapter.value.id}:${course.value.version ?? 0}` : ''),
  nextKey => {
    teardownSession()
    catalogExpanded.value = false
    syncError.value = ''
    completionNotice.value = ''
    if (!nextKey || !course.value || !chapter.value || !snapshot.value) return

    const seeded = cloneChapterRecord(record(snapshot.value.state, course.value, chapter.value))
    seeded.times = seeded.times ? [...seeded.times] : []
    if (chapter.value.kind === 'slides') {
      const total = chapter.value.slides?.length || 0
      seeded.page = total ? Math.max(0, Math.min(seeded.page || 0, total - 1)) : 0
    }
    videoCheckpoint = chapter.value.kind === 'video' ? { position: seeded.position, seconds: seeded.seconds } : null
    liveMark.value = seeded
    wall = performance.now()
    lastPageTime = performance.now()
    lastWrite = 0
    prevVideoTime = null
    completionSent = false
    activeSession = studyCoordinator.begin(
      {
        course: course.value.id,
        chapter: chapter.value.id,
        version: course.value.version ?? 0,
      },
      () => liveMark.value,
      confirmCompletion,
    )
  },
  { immediate: true },
)

onMounted(() => {
  tickTimer = window.setInterval(tick, 500)
  retryTimer = window.setInterval(() => studyCoordinator.retry(), 15000)
  window.addEventListener('pagehide', handlePageHide)
  document.addEventListener('visibilitychange', handlePageHide)
  window.addEventListener('online', handleOnline)
  registerStudyLogoutFlusher(async () => {
    tick()
    saveProgress()
    await studyCoordinator.flush()
    return studyCoordinator.pendingCount() === 0
  })
})

onBeforeUnmount(() => {
  if (tickTimer !== undefined) window.clearInterval(tickTimer)
  if (retryTimer !== undefined) window.clearInterval(retryTimer)
  window.removeEventListener('pagehide', handlePageHide)
  document.removeEventListener('visibilitychange', handlePageHide)
  window.removeEventListener('online', handleOnline)
  registerStudyLogoutFlusher(null)
  teardownSession()
  if (hasWrites) {
    // The server also updates certificates, assignment status and aggregate counts.
    session.finishStudy(studyCoordinator.flush().then(() => !studyCoordinator.pendingCount()))
  }
})
</script>

<template>
  <template v-if="course && chapter && snapshot && visible && effectiveState">
    <PageHeader
      :title="course.title"
      :description="`第 ${chapterIndex + 1} 节 / 共 ${course.chapters.length} 节 · ${chapter.title}`"
    >
      <RouterLink class="btn" :to="{ name: 'course-detail', params: { id: course.id } }">
        <UiIcon name="back" />课程详情
      </RouterLink>
    </PageHeader>

    <UiBanner v-if="syncError" tone="danger">{{ syncError }}</UiBanner>
    <UiBanner v-else-if="completionNotice">{{ completionNotice }}</UiBanner>

    <div class="learn-workspace">
      <div class="learnlayout">
      <aside id="learnlist" class="panel pad learnlist" :class="{ expanded: catalogExpanded }">
        <h2>章节目录</h2>
        <span class="footnote learn-course-progress-label">课程总进度</span>
        <div id="learn-progress">
          <div class="tinyrow">
            <div class="track grow"><i :style="{ width: `${coursePercent}%` }" /></div>
            <small>{{ coursePercent }}%</small>
          </div>
        </div>
        <hr class="rule" />
        <RouterLink
          v-for="(item, index) in course.chapters"
          :key="item.id"
          class="row"
          :class="{ active: item.id === chapter.id }"
          :to="{ name: 'learn', params: { id: course.id, chapter: item.id } }"
        >
          <UiIcon :name="record(effectiveState, course, item).done ? 'check' : item.kind === 'video' ? 'video' : 'ppt'" />
          <span>{{ index + 1 }}. {{ item.title }}</span>
        </RouterLink>
      </aside>

      <div class="panel pad media">
        <div class="labelrow subheading">
          <h2>{{ chapter.title }}</h2>
          <span id="learn-status">
            <span class="chip" :class="{ success: liveMark.done }">{{ liveMark.done ? '已完成' : '学习中' }}</span>
          </span>
        </div>

        <VideoPlayerStage
          v-if="chapter.kind === 'video'"
          ref="videoStageRef"
          :key="`${course.id}:${chapter.id}`"
          :course="course"
          :chapter="chapter"
          :rendition="chapter.asset ? snapshot.state.renditions?.[chapter.asset] : undefined"
          :site-settings="snapshot.state.siteSettings"
          :chapter-percent="chapterPercent"
          :resume-position="liveMark.position || 0"
          @sample="tick"
          @metadata="handleVideoMetadata"
          @flush="tick(); saveProgress()"
          @seeking="handleVideoSeeking"
          @seeked="handleVideoSeeked"
          @play="handleVideoPlay"
          @error="syncError = $event"
        />

        <SlidePlayerStage
          v-else
          :key="`slides:${course.id}:${chapter.id}`"
          :course="course"
          :chapter="chapter"
          :rendition="chapter.asset ? snapshot.state.renditions?.[chapter.asset] : undefined"
          :page="liveMark.page || 0"
          :chapter-percent="chapterPercent"
          :read-pages-count="readPagesCount"
          @change-page="handleSlidePageChange"
        />

        <nav v-if="course.chapters.length > 1" class="lesson-navigation" aria-label="章节切换">
          <button
            type="button"
            class="btn mobile-catalog"
            :aria-expanded="catalogExpanded"
            aria-controls="learnlist"
            @click="catalogExpanded = !catalogExpanded"
          >
            <UiIcon name="menu" />目录
          </button>
          <RouterLink
            v-if="nextChapter"
            class="btn"
            :class="{ primary: coursePercent < 100 }"
            :to="{ name: 'learn', params: { id: course.id, chapter: nextChapter.id } }"
          >
            下一节<UiIcon name="chevr" />
          </RouterLink>
        </nav>

        <div v-if="coursePercent === 100" class="actions course-social-actions">
          <UiButton primary icon="task" @click="showQuiz = true">去测验</UiButton>
        </div>
      </div>
    </div>

      <LearningTools
        :course="course"
        :chapter="chapter"
        :state="snapshot.state"
        @note-saved="handleNoteSaved"
      />
    </div>

    <QuizDialog v-if="showQuiz" :course="course.id" @close="showQuiz = false" />
  </template>

  <EmptyState v-else message="当前章节不可访问。">
    <RouterLink class="btn" :to="{ name: 'courses' }">返回课程中心</RouterLink>
  </EmptyState>
</template>
