<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Announcement, Course } from '../api/types'
import { resumeChapter, canLearn, hasActivity, progress, record, courseTask } from '../domain/courses'
import { formatVideoTime } from '../domain/study'
import { featuredCourses, homeStudyParts, recommendedCourses } from '../domain/reports'
import { learnerTasks } from '../domain/tasks'
import { useSessionStore } from '../stores/session'
import CourseCard from '../components/CourseCard.vue'
import CourseCover from '../components/CourseCover.vue'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import UiDialog from '../components/UiDialog.vue'
import UiIcon from '../components/UiIcon.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const selectedCategory = ref('全部')
const activeAnnouncement = ref<Announcement | null>(null)

const visibleCourses = computed(() => {
  if (!snapshot.value) return []
  return (snapshot.value.state.courses || []).filter(course => canLearn(course, snapshot.value!.user.dept))
})

const featured = computed(() => featuredCourses(visibleCourses.value, Boolean(snapshot.value?.state.featuredConfigured)))
const completedCount = computed(() => {
  if (!snapshot.value) return 0
  return visibleCourses.value.filter(course => progress(snapshot.value!.state, course) === 100).length
})

const pending = computed(() => {
  const groups = learnerTasks(snapshot.value)
  return [...groups.已逾期, ...groups.待完成]
})
const taskLink = computed(() => ({ name: 'tasks', query: pending.value[0]?.days < 0 ? { tab: 'late' } : {} }))
const hour = Number(new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Shanghai', hour: '2-digit' }).format(new Date()))
const greeting = hour < 12 ? '上午好' : hour < 18 ? '下午好' : '晚上好'
const reminder = computed(() => {
  const late = pending.value.filter(item => item.days < 0).length
  if (late) return `有 ${late} 项任务已逾期，请查看任务详情。`
  if (pending.value.length) return `还有 ${pending.value.length} 项学习任务待完成。`
  return completedCount.value ? `已完成 ${completedCount.value} 门课程。` : undefined
})

const studyParts = computed(() =>
  snapshot.value ? homeStudyParts(snapshot.value.state, visibleCourses.value) : (['0', '分钟'] as [string, string]),
)

const inProgressCourses = computed(() => {
  if (!snapshot.value) return []
  const state = snapshot.value.state
  return visibleCourses.value
    .filter(course => hasActivity(state, course) && progress(state, course) < 100)
    .sort((a, b) => (state.touch?.[b.id] || 0) - (state.touch?.[a.id] || 0))
})

const startedCount = computed(() => completedCount.value + inProgressCourses.value.length)
const completionRate = computed(() => startedCount.value
  ? Math.round(completedCount.value * 100 / startedCount.value) : 0)

const nextTask = computed(() => {
  const available = pending.value.filter(row => !row.missed && !row.quizPending)
  return available.find(row => row.task.required !== false) || available[0]
})
const focusCourse = computed(() => inProgressCourses.value[0]
  || nextTask.value?.course
  || featured.value[0] || visibleCourses.value[0])
const resume = computed(() => inProgressCourses.value.length ? resumeDetails(inProgressCourses.value[0]) : null)
const focusLabel = computed(() => {
  if (resume.value) return '继续学习'
  if (nextTask.value) return nextTask.value.task.required === false ? '选修任务' : '必修课程'
  return featured.value.length ? '本期精选' : '推荐课程'
})
const highlights = computed(() => featured.value.filter(course => course !== focusCourse.value).slice(0, 3))

const candidates = computed(() => visibleCourses.value.filter(course =>
  course !== focusCourse.value && !highlights.value.includes(course) && !hasActivity(snapshot.value!.state, course)))
const categories = computed(() => ['全部', ...new Set(candidates.value.map(course => course.category).filter(Boolean))])
const recommended = computed(() => {
  if (!snapshot.value) return []
  return recommendedCourses(snapshot.value.state, candidates.value, new Set(), selectedCategory.value)
})

const publishedAnnouncements = computed(() =>
  [...(snapshot.value?.state.announcements || [])]
    .filter(item => item.published !== false)
    .sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) || String(b.updated || '').localeCompare(String(a.updated || '')))
    .slice(0, 3),
)

const topNotices = computed(() => (snapshot.value?.state.notices || []).slice(0, 3))

const todayDisplay = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'long',
}).format(new Date())

function plainText(text?: string): string {
  return String(text || '')
    .replace(/\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi, '')
    .replace(/\s+/g, ' ')
    .trim()
}

function shortDate(value?: string): string {
  const match = String(value || '').match(/(\d{4})-(\d{2})-(\d{2})/)
  return match ? `${match[2]}-${match[3]}` : plainText(value)
}

function resumeDetails(course: Course) {
  if (!snapshot.value) return { chapterId: course.chapters[0]?.id || '', chapterLabel: '', position: '', pct: 0 }
  const state = snapshot.value.state
  const ch = resumeChapter(state, course)
  if (!ch) return { chapterId: '', chapterLabel: '', position: '', pct: 0 }
  const mark = record(state, course, ch)
  const index = course.chapters.indexOf(ch)
  let position = ''
  if (ch.kind === 'video' && (mark.position || 0) > 0) {
    position = `上次看到 ${formatVideoTime(mark.position || 0)}`
  } else if (ch.kind === 'slides' && Number.isInteger(mark.page) && ch.slides?.length) {
    position = `上次读到第 ${Math.min((mark.page || 0) + 1, ch.slides.length)} 页`
  }
  return {
    chapterId: ch.id,
    chapterLabel: `第 ${index + 1} 节 · ${ch.title}`,
    position,
    pct: progress(state, course),
  }
}

</script>

<template>
  <template v-if="snapshot">
    <PageHeader
      :title="`${greeting}，${snapshot.user.name}`"
      :description="reminder"
    >
      <span class="date home-date"><UiIcon name="cal" />{{ todayDisplay }}</span>
    </PageHeader>

    <div class="study-desk desk-columns">
      <div class="desk-stack">
        <section v-if="focusCourse" class="panel study-focus">
          <div class="sec-title"><h2>{{ focusLabel }}</h2></div>
          <div class="focus-main">
            <div class="focus-cover"><CourseCover :course="focusCourse" :state="snapshot.state" /></div>
            <div class="focus-copy">
              <h3 :title="focusCourse.title">{{ focusCourse.title }}</h3>
              <p v-if="resume" :title="resume.chapterLabel">{{ resume.chapterLabel }}</p>
              <p v-else>{{ [focusCourse.author, focusCourse.category].filter(Boolean).join(' · ') }}</p>
              <div v-if="resume" class="tinyrow resume-progress">
                <span v-if="resume.position" class="resume-position">{{ resume.position }}</span>
                <div class="track grow"><i :style="{ width: resume.pct + '%' }" /></div>
                <span>{{ resume.pct }}%</span>
              </div>
              <RouterLink class="btn primary" :to="resume ? { name: 'learn', params: { id: focusCourse.id, chapter: resume.chapterId } } : { name: 'course-detail', params: { id: focusCourse.id } }">
                <UiIcon name="play" />{{ resume ? '继续学习' : '查看课程' }}
              </RouterLink>
            </div>
          </div>
        </section>
        <EmptyState v-else message="暂无可见课程。" />

        <section class="panel pad study-tasks">
          <div class="sec-title">
            <h2>我的任务</h2>
            <RouterLink class="linkbtn" :to="taskLink">全部任务<UiIcon name="chevr" /></RouterLink>
          </div>
          <RouterLink v-for="row in pending.slice(0, 3)" :key="row.task.id" class="desk-row"
            :to="row.missed || row.quizPending ? { name: 'tasks', query: { tab: row.days < 0 ? 'late' : 'pending' } } : { name: 'course-detail', params: { id: row.course.id } }">
            <span class="desk-symbol"><UiIcon name="task" /></span>
            <b :title="row.task.title || row.course.title">{{ row.task.title || row.course.title }}</b>
            <span class="chip" :class="row.tone">{{ row.label }}</span>
            <small :class="{ 'task-alert': row.missed || row.quizPending }">{{ row.missed ? '已停止计入' : row.quizPending ? '待测验' : row.task.due }}</small>
            <UiIcon name="chevr" />
          </RouterLink>
          <p v-if="!pending.length" class="overview-empty">暂无待完成任务。</p>
        </section>
      </div>

      <div class="desk-stack">
        <section class="panel study-summary" aria-label="学习概览">
          <div class="sec-title"><h2>学习概览</h2></div>
          <div class="summary-main">
            <RouterLink class="completion-ring" :to="{ name: 'my-learning' }"
              :aria-label="startedCount ? `已开始 ${startedCount} 门，已完成 ${completedCount} 门，完成率 ${completionRate}%` : '暂无学习记录'">
              <svg viewBox="0 0 120 120" aria-hidden="true">
                <defs>
                  <linearGradient id="completion-color" x1="0" y1="0" x2="1" y2="1">
                    <stop stop-color="var(--brand)" />
                    <stop offset="1" stop-color="var(--brand-mid)" />
                  </linearGradient>
                </defs>
                <circle cx="60" cy="60" r="54" stroke="var(--line)" />
                <circle v-if="completionRate" cx="60" cy="60" r="54" pathLength="100"
                  stroke="url(#completion-color)" stroke-linecap="round" stroke-dasharray="100"
                  :stroke-dashoffset="100 - completionRate" transform="rotate(-90 60 60)" />
              </svg>
              <strong>{{ startedCount ? completionRate + '%' : '—' }}</strong>
              <small>{{ startedCount ? '课程完成率' : '尚未开始' }}</small>
            </RouterLink>
            <div class="summary-details">
              <RouterLink :to="{ name: 'my-learning' }"><span>进行中</span><b>{{ inProgressCourses.length }} 门</b></RouterLink>
              <RouterLink :to="{ name: 'my-learning', query: { tab: 'done' } }"><span>已完成</span><b>{{ completedCount }} 门</b></RouterLink>
              <div><span>学习时长</span><b>{{ studyParts.join(' ') }}</b></div>
            </div>
          </div>
        </section>

        <section class="panel home-board">
          <div class="sec-title">
            <h2>通知公告</h2>
            <RouterLink class="linkbtn" :to="{ name: 'notifications' }">
              通知中心<UiIcon name="chevr" />
            </RouterLink>
          </div>
          <div class="home-board-list">
            <template v-if="publishedAnnouncements.length">
              <button
                v-for="post in publishedAnnouncements"
                :key="post.id"
                type="button"
                class="home-news-item"
                @click="activeAnnouncement = post"
              >
                <span class="desk-symbol"><UiIcon name="notice" /></span>
                <span class="home-news-copy">
                  <b>{{ plainText(post.title) || '公告' }}</b>
                  <span v-if="plainText(post.content) && plainText(post.content) !== plainText(post.title)" class="home-news-excerpt">
                    {{ plainText(post.content) }}
                  </span>
                </span>
                <small>{{ shortDate(post.updated) }}</small>
              </button>
            </template>
            <template v-else-if="topNotices.length">
              <RouterLink
                v-for="notice in topNotices"
                :key="notice.id"
                class="home-news-item"
                :to="{ name: 'notifications' }"
              >
                <span class="desk-symbol"><UiIcon name="notice" /></span>
                <span class="home-news-copy">
                  <b>{{ plainText(notice.title) || '通知' }}</b>
                </span>
                <small>{{ shortDate(notice.date) }}</small>
              </RouterLink>
            </template>
            <p v-else class="home-board-empty">
              <span class="home-board-mark"><UiIcon name="notice" /></span>
              暂无公告。
            </p>
          </div>
        </section>
      </div>
    </div>

    <section v-if="highlights.length" class="section study-picks" :class="{ 'single-pick': highlights.length === 1 }">
      <div class="sec-title"><h2>精选课程</h2><RouterLink class="linkbtn" :to="{ name: 'courses' }">课程中心<UiIcon name="chevr" /></RouterLink></div>
      <div class="coursegrid recommend-grid">
        <RouterLink v-for="course in highlights" :key="course.id" class="course course-tile" :to="{ name: 'course-detail', params: { id: course.id } }">
          <CourseCard :course="course" :state="snapshot.state" :context="courseTask(snapshot.state, course, true) ? '必修' : '选修'" show-length featured />
        </RouterLink>
      </div>
    </section>

    <section v-if="candidates.length" class="section study-recommendations">
      <div class="sec-title">
        <h2>推荐课程</h2>
        <div class="sectabs">
          <button
            v-for="category in categories"
            :key="category"
            type="button"
            class="pill"
            :class="{ sel: selectedCategory === category }"
            :aria-pressed="selectedCategory === category"
            @click="selectedCategory = category"
          >
            {{ category }}
          </button>
        </div>
      </div>
      <div v-if="recommended.length" class="coursegrid recommend-grid">
        <RouterLink
          v-for="course in recommended"
          :key="course.id"
          class="course course-tile"
          :to="{ name: 'course-detail', params: { id: course.id } }"
        >
          <CourseCard
            :course="course"
            :state="snapshot.state"
            :context="courseTask(snapshot.state, course, true) ? '必修' : '选修'"
            show-length
            featured
          />
        </RouterLink>
      </div>
      <EmptyState v-else :message="selectedCategory === '全部' ? '暂无其他推荐课程。' : '该分类暂无推荐课程。'" />
    </section>

    <UiDialog v-if="activeAnnouncement" :title="activeAnnouncement.title" @close="activeAnnouncement = null">
      <p class="plain-text">{{ activeAnnouncement.content }}</p>
      <p class="meta">{{ activeAnnouncement.updated }}</p>
    </UiDialog>
  </template>
</template>
