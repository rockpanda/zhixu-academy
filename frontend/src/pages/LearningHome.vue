<script setup>
import { computed, onUpdated } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import CourseCard from "../components/CourseCard.vue";
import EmptyState from "../components/EmptyState.vue";
import HeroCarousel from "../components/HeroCarousel.vue";
import LearningOverview from "../components/LearningOverview.vue";
import NoticeCard from "../components/NoticeCard.vue";
import PageHeader from "../components/PageHeader.vue";
import Tabs from "../components/Tabs.vue";
import { continueLearningAction, homeGreeting, isReadOnlyAccount } from "../domain/copy.js";
import { icon } from "../icons.js";

const access = computed(() => {
  ui.tick;
  const z = window.zhixu;
  return {
    management: z.hasManagementWorkspace(),
    readOnly: isReadOnlyAccount({
      edit: z.canEdit(),
      assign: z.canAssign(),
      manageUsers: z.canManageUsers(),
      report: z.canReport(),
      audit: z.roleNames().includes("审计只读"),
    }),
    name: z.displayName,
  };
});

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const all = z.state.courses.filter(z.visible);
  const featured = z.featuredCourses(all);
  const tasks = z.mine().filter((task) => !z.taskDone(task));
  const percentages = new Map(all.map((course) => [course.id, z.progress(course)]));
  const started = new Set(all.filter(z.hasLearningActivity).map((course) => course.id));
  const inProgress = all.filter((course) => started.has(course.id) && percentages.get(course.id) < 100)
    .sort((a, b) => (z.state.touch[b.id] || 0) - (z.state.touch[a.id] || 0));
  const completed = all.filter((course) => percentages.get(course.id) === 100).length;
  const interests = new Set(all.filter((course) => z.state.fav.includes(course.id) || started.has(course.id)).map((course) => course.category));
  const featuredIds = new Set(featured.map((course) => course.id));
  const category = z.transient.rec || "全部";
  const candidates = all.filter((course) => category === "全部" || course.category === category)
    .sort((a, b) => Number(interests.has(b.category)) - Number(interests.has(a.category)) || b.date.localeCompare(a.date));
  const pinned = candidates.filter((course) => course.recommendationPinned);
  const unpinned = candidates.filter((course) => !course.recommendationPinned);
  const fresh = unpinned.filter((course) => !featuredIds.has(course.id) && !started.has(course.id));
  const recommended = [...pinned, ...(fresh.length ? fresh : unpinned.filter((course) => featuredIds.has(course.id)))].slice(0, 3);
  const study = z.homeStudyParts();
  const posts = (z.state.announcements || []).filter((item) => item.published !== false)
    .sort((a, b) => Number(!!b.pinned) - Number(!!a.pinned) || String(b.updated || "").localeCompare(String(a.updated || "")));
  const news = posts.length
    ? posts.slice(0, 3).map((post) => ({
      id: post.id,
      title: z.homePlain(post.title) || "公告",
      date: z.homeDateLabel(post.updated),
      excerpt: z.homePlain(post.content),
      action: "bulletin",
    }))
    : (z.state.notices || []).slice(0, 3).map((post) => ({
      id: post.id,
      title: z.homePlain(post.title) || "通知",
      date: z.homeDateLabel(post.date),
      excerpt: "",
      href: "#/notifications",
    }));
  return {
    all,
    featured,
    inProgress,
    completed,
    recommended,
    category,
    news,
    date: new Intl.DateTimeFormat("zh-CN", { timeZone: "Asia/Shanghai", year: "numeric", month: "long", day: "numeric", weekday: "long" }).format(new Date()),
    glance: [
      { name: "待办", value: String(tasks.length), unit: "", href: "#/tasks", icon: "task" },
      { name: "累计学习", value: study[0], unit: study[1], href: "", icon: "clock" },
      { name: "已完成", value: String(completed), unit: "门", href: "#/my-learning", icon: "check" },
    ],
    subjects: ["全部", ...z.subjects],
  };
});

const greeting = computed(() => homeGreeting(access.value.name, {
  management: access.value.management,
  completed: model.value.completed,
}));

const categories = computed(() => model.value.subjects.map((subject) => ({ value: subject, label: subject })));
const browse = computed(() => continueLearningAction(access.value.readOnly));
const featuredEmpty = computed(() => (model.value.all.length ? "暂未设置精选课程" : "暂无可见课程"));

function selectCategory(value) {
  window.zhixu.transient.rec = value;
  window.__zhixu.touch();
}

function resumeMeta(course) {
  const z = window.zhixu;
  const chapter = z.firstCh(course);
  const record = z.mark(course.id, chapter.id);
  const position = chapter.kind === "video" && record.position > 0
    ? `上次看到 ${z.time(record.position)}`
    : chapter.kind === "slides" && Number.isInteger(record.page)
      ? `上次读到第 ${Math.min(record.page + 1, chapter.slides.length)} 页`
      : "";
  return {
    chapter: `第 ${course.chapters.indexOf(chapter) + 1} 节 · ${chapter.title}`,
    position,
    progress: z.progress(course),
    href: z.learnLink(course),
  };
}

function taskLabel(course) {
  return window.zhixu.myTask(course) ? "必修" : "选修";
}
function courseHref(course) {
  return window.zhixu.courseLink(course);
}

onUpdated(() => window.__zhixu.afterPaint());
</script>

<template>
  <PageHeader :title="greeting.title" :description="greeting.subtitle">
    <span class="date home-date"><span v-html="icon('cal')" />{{ model.date }}</span>
  </PageHeader>
  <div class="overview home-overview">
    <HeroCarousel v-if="model.featured.length" :courses="model.featured" />
    <EmptyState v-else level="module" :title="featuredEmpty" :action="{ label: '浏览课程', href: '#/courses' }" />
    <LearningOverview :items="model.glance" />
    <NoticeCard :items="model.news" />
  </div>
  <section class="section resume-section">
    <div class="sec-title">
      <h2>继续学习 <span v-if="model.inProgress.length" class="count">{{ model.inProgress.length }}</span></h2>
      <Button variant="text" href="#/my-learning">我的学习<span v-html="icon('chevr')" /></Button>
    </div>
    <div v-if="model.inProgress.length" class="resumelist">
      <CourseCard
        v-for="course in model.inProgress.slice(0, 4)"
        :key="course.id"
        variant="resume"
        :course="course"
        :href="resumeMeta(course).href"
        :chapter="resumeMeta(course).chapter"
        :position="resumeMeta(course).position"
        :progress="resumeMeta(course).progress"
      />
    </div>
    <EmptyState v-else level="module" title="还没有进行中的课程" :action="browse" />
  </section>
  <section class="section">
    <div class="sec-title">
      <h2>推荐课程</h2>
      <Tabs kind="pill" label="课程分类" :model-value="model.category" :options="categories" @update:model-value="selectCategory" />
    </div>
    <div v-if="model.recommended.length" class="coursegrid recommend-grid">
      <CourseCard
        v-for="course in model.recommended"
        :key="course.id"
        :course="course"
        show-length
        :context="taskLabel(course)"
        :href="courseHref(course)"
      />
    </div>
    <EmptyState v-else level="module" icon-name="" :title="model.category === '全部' ? '暂无其他推荐课程。' : '该分类暂无推荐课程。'" />
  </section>
</template>
