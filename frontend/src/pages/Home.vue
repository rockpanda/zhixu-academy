<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { Announcement, Course } from '../api/types'
import { canLearn, hasActivity, progress, record, courseTask } from '../domain/courses'
import { formatVideoTime } from '../domain/study'
import { courseVideoLengthLabel, featuredCourses, homeStudyParts, recommendedCourses } from '../domain/reports'
import { taskDoneForPerson, taskOpen } from '../domain/tasks'
import { useSessionStore } from '../stores/session'
import CourseCard from '../components/CourseCard.vue'
import CourseCover from '../components/CourseCover.vue'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import UiDialog from '../components/UiDialog.vue'
import UiIcon from '../components/UiIcon.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const heroIndex = ref(0)
const heroPaused = ref(false)
const selectedCategory = ref('全部')
const activeAnnouncement = ref<Announcement | null>(null)

const visibleCourses = computed(() => {
  if (!snapshot.value) return []
  return (snapshot.value.state.courses || []).filter(course => canLearn(course, snapshot.value!.user.dept))
})

const featured = computed(() => featuredCourses(visibleCourses.value, Boolean(snapshot.value?.state.featuredConfigured)))
const activeHero = computed(() => (featured.value.length ? featured.value[heroIndex.value % featured.value.length] : undefined))

const completedCount = computed(() => {
  if (!snapshot.value) return 0
  return visibleCourses.value.filter(course => progress(snapshot.value!.state, course) === 100).length
})

const pendingTasksCount = computed(() => {
  if (!snapshot.value) return 0
  const state = snapshot.value.state
  const visibleIds = new Set(visibleCourses.value.map(course => course.id))
  return (state.tasks || []).filter(
    task =>
      task.state !== 'withdrawn' &&
      taskOpen(task) &&
      task.people.includes('me') &&
      visibleIds.has(task.course) &&
      !taskDoneForPerson(state, task, 'me'),
  ).length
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
    .slice(0, 4)
})

const recommended = computed(() => {
  if (!snapshot.value) return []
  const featuredIds = new Set(featured.value.map(course => course.id))
  return recommendedCourses(snapshot.value.state, visibleCourses.value, featuredIds, selectedCategory.value)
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

function heroDescription(course: Course): string {
  const normalize = (value: string) => value.normalize('NFKC').toLowerCase().replace(/[\p{P}\s]/gu, '')
  const titleNorm = normalize(course.title)
  const intro = course.intro?.trim()
  if (intro && normalize(intro) !== titleNorm) return intro
  const chapters = [...new Set(course.chapters.map(ch => ch.title.trim()).filter(name => name && normalize(name) !== titleNorm))].slice(0, 2)
  return chapters.length ? `课程内容包括${chapters.join('、')}。` : ''
}

function heroMeta(course: Course): string[] {
  const learners = snapshot.value?.state.courseStats?.[course.id]?.started || 0
  return [
    course.author ? `${course.author} 主讲` : '',
    `${course.chapters.length} 个章节`,
    courseVideoLengthLabel(course),
    learners > 0 ? `${learners} 人已学习` : '',
  ].filter(Boolean)
}

function resumeDetails(course: Course) {
  if (!snapshot.value) return { chapterId: course.chapters[0]?.id || '', chapterLabel: '', position: '', pct: 0 }
  const state = snapshot.value.state
  const ch = course.chapters.find(item => !record(state, course, item).done) || course.chapters[0]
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

function stepHero(delta: number) {
  if (!featured.value.length) return
  heroIndex.value = (heroIndex.value + delta + featured.value.length) % featured.value.length
}

let heroTimer: number | undefined
onMounted(() => {
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
  heroTimer = window.setInterval(() => {
    if (
      featured.value.length < 2 ||
      document.hidden ||
      reducedMotion.matches ||
      heroPaused.value ||
      document.querySelector('dialog[open]')
    ) {
      return
    }
    stepHero(1)
  }, 6000)
})

onBeforeUnmount(() => {
  if (heroTimer !== undefined) window.clearInterval(heroTimer)
})
</script>

<template>
  <template v-if="snapshot">
    <PageHeader
      :title="`欢迎回来，${snapshot.user.name}`"
      :description="completedCount ? `你已完成 ${completedCount} 门课程。` : undefined"
    >
      <span class="date home-date"><UiIcon name="cal" />{{ todayDisplay }}</span>
    </PageHeader>

    <div class="overview home-overview">
      <section
        v-if="activeHero"
        class="hero"
        aria-label="本期精选"
        @mouseenter="heroPaused = true"
        @mouseleave="heroPaused = false"
        @focusin="heroPaused = true"
        @focusout="heroPaused = false"
      >
        <div class="hero-art" aria-hidden="true">
          <CourseCover :course="activeHero" :state="snapshot.state" />
        </div>
        <div class="hero-content">
          <span class="hero-tag"><UiIcon name="spark" />本期精选</span>
          <h2>{{ activeHero.title }}</h2>
          <p class="hero-desc">{{ heroDescription(activeHero) }}</p>
          <div class="hero-meta">
            <span v-for="item in heroMeta(activeHero)" :key="item">{{ item }}</span>
          </div>
          <RouterLink class="btn primary" :to="{ name: 'course-detail', params: { id: activeHero.id } }">
            <UiIcon name="book" />查看课程
          </RouterLink>
        </div>
        <div v-if="featured.length > 1" class="hero-pager" role="group" aria-label="切换精选课程">
          <button type="button" class="hero-arrow" aria-label="上一门精选课程" @click="stepHero(-1)">
            <UiIcon name="left" />
          </button>
          <button
            v-for="(item, index) in featured"
            :key="item.id"
            type="button"
            class="hero-dot"
            :class="{ sel: index === heroIndex % featured.length }"
            :aria-current="index === heroIndex % featured.length"
            :aria-label="`精选课程 ${index + 1}，${item.title}`"
            @click="heroIndex = index"
          >
            <i />
          </button>
          <button type="button" class="hero-arrow" aria-label="下一门精选课程" @click="stepHero(1)">
            <UiIcon name="chevr" />
          </button>
        </div>
      </section>
      <EmptyState v-else :message="visibleCourses.length ? '暂未设置精选课程' : '暂无可见课程'">
        <RouterLink class="btn" :to="{ name: 'courses' }">浏览课程</RouterLink>
      </EmptyState>

      <section class="panel home-glance" aria-label="学习概览">
        <div class="sec-title"><h2>学习概览</h2></div>
        <div class="home-glance-stats">
          <RouterLink class="home-glance-stat" :to="{ name: 'tasks' }">
            <span class="home-glance-label"><UiIcon name="task" /><small>待办</small></span>
            <span class="home-glance-value"><b>{{ pendingTasksCount }}</b><em /></span>
          </RouterLink>
          <span class="home-glance-stat">
            <span class="home-glance-label"><UiIcon name="clock" /><small>累计学习</small></span>
            <span class="home-glance-value"><b>{{ studyParts[0] }}</b><em>{{ studyParts[1] }}</em></span>
          </span>
          <RouterLink class="home-glance-stat" :to="{ name: 'my-learning' }">
            <span class="home-glance-label"><UiIcon name="check" /><small>已完成</small></span>
            <span class="home-glance-value"><b>{{ completedCount }}</b><em>门</em></span>
          </RouterLink>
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

    <section class="section resume-section">
      <div class="sec-title">
        <h2>继续学习 <span v-if="inProgressCourses.length" class="count">{{ inProgressCourses.length }}</span></h2>
        <RouterLink class="linkbtn" :to="{ name: 'my-learning' }">
          我的学习<UiIcon name="chevr" />
        </RouterLink>
      </div>
      <div v-if="inProgressCourses.length" class="resumelist">
        <RouterLink
          v-for="course in inProgressCourses"
          :key="course.id"
          class="resume"
          :to="{ name: 'learn', params: { id: course.id, chapter: resumeDetails(course).chapterId } }"
        >
          <span class="resume-art"><CourseCover :course="course" :state="snapshot.state" /></span>
          <div class="grow">
            <h3 :title="course.title">{{ course.title }}</h3>
            <small class="meta resume-chapter" :title="resumeDetails(course).chapterLabel">
              {{ resumeDetails(course).chapterLabel }}
            </small>
            <small v-if="resumeDetails(course).position" class="resume-position">
              {{ resumeDetails(course).position }}
            </small>
          </div>
          <div class="resume-footer">
            <div class="tinyrow">
              <div class="track grow"><i :style="{ width: `${resumeDetails(course).pct}%` }" /></div>
              <small>{{ resumeDetails(course).pct }}%</small>
            </div>
            <span class="resume-play"><UiIcon name="play" />继续</span>
          </div>
        </RouterLink>
      </div>
      <EmptyState v-else message="还没有进行中的课程。" />
    </section>

    <section class="section">
      <div class="sec-title">
        <h2>推荐课程</h2>
        <div class="sectabs">
          <button
            v-for="category in ['全部', ...snapshot.subjects]"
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
