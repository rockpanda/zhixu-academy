<script setup>
import { computed, onUpdated } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import ProgressBar from "../components/ProgressBar.vue";
import Tabs from "../components/Tabs.vue";
import { icon } from "../icons.js";

const tabs = [
  { value: "课程介绍", label: "课程介绍" },
  { value: "章节目录", label: "章节目录" },
];

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const course = z.course(ui.id);
  if (!z.visible(course)) {
    return { missing: course?.status === "已下架" ? "该课程已下架。" : "该课程暂不可访问。" };
  }
  const task = z.myTask(course);
  const started = z.state.courseStats?.[course.id]?.started ?? z.people.filter((person) => z.learnt(course, person[0])).length;
  return {
    course,
    task,
    progress: z.progress(course),
    started,
    tab: z.transient.detailTab === "章节目录" ? "章节目录" : "课程介绍",
    learnt: z.learnt(course),
    quiz: z.platformEnabled(),
  };
});

const art = computed(() => (model.value.course ? window.zhixu.courseArt(model.value.course) : ""));
const action = computed(() => {
  if (model.value.missing) return null;
  const label = model.value.progress === 100 ? "复习课程" : model.value.learnt ? "继续学习" : "开始学习";
  return { label, href: window.zhixu.learnLink(model.value.course) };
});

function select(tab) {
  window.zhixu.transient.detailTab = tab;
  window.__zhixu.touch();
}
function chapterMeta(chapter) {
  return chapter.kind === "video" ? `视频 · ${window.zhixu.time(chapter.duration || 0)}` : `课件 · ${chapter.slides.length} 页`;
}
function chapterDone(chapter) {
  return window.zhixu.mark(model.value.course.id, chapter.id).done;
}
function chapterHref(chapter) {
  return window.zhixu.href("learn", model.value.course.id, chapter.id);
}
function taskState() {
  if (!model.value.task) return "";
  return window.zhixu.taskDone(model.value.task) ? "任务已完成" : window.zhixu.remaining(model.value.task);
}

onUpdated(() => window.zhixu.refreshArt());
</script>

<template>
  <EmptyState v-if="model.missing" level="page" :title="model.missing" :action="{ label: '返回课程中心', href: '#/courses' }" />
  <template v-else>
    <PageHeader :title="model.course.title" :description="`${model.course.category} · ${model.course.dept} 发布`">
      <Button variant="text" href="#/courses"><span v-html="icon('back')" />课程中心</Button>
    </PageHeader>
    <div class="split">
      <div class="panel pad">
        <div class="detailhead">
          <div class="detailart" v-html="art" />
          <div class="grow">
            <Badge :text="model.task ? '必修课程' : '选修课程'" />
            <h2>课程概览</h2>
            <p>{{ model.course.intro }}</p>
            <p class="footnote">{{ model.course.author }} 主讲 · {{ model.course.chapters.length }} 个章节 · {{ model.started }} 人已开始</p>
            <div v-if="model.course.tags?.length" class="chips">
              <Badge v-for="tag in model.course.tags" :key="tag" :text="tag" tone="neutral" />
            </div>
          </div>
        </div>
        <Tabs class="tabsection" label="课程内容" :model-value="model.tab" :options="tabs" @update:model-value="select" />
        <template v-if="model.tab === '课程介绍'">
          <h3>你将学到</h3>
          <ul class="listplain">
            <li v-for="chapter in model.course.chapters" :key="chapter.id">{{ chapter.title }}</li>
          </ul>
          <p class="prompt">视频需观看 {{ model.course.threshold }}% 的有效片段。课件需逐页阅读，每页至少停留 {{ model.course.dwell }} 秒。全部章节达标后，课程自动完成。</p>
        </template>
        <template v-else>
          <a v-for="(chapter, index) in model.course.chapters" :key="chapter.id" class="row" :href="chapterHref(chapter)">
            <span class="tileicon" v-html="icon(chapter.kind === 'video' ? 'video' : 'ppt')" />
            <div class="grow">
              <b>{{ index + 1 }}. {{ chapter.title }}</b>
              <p>{{ chapterMeta(chapter) }}</p>
            </div>
            <Badge :text="chapterDone(chapter) ? '已完成' : '去学习'" :tone="chapterDone(chapter) ? 'success' : 'neutral'" />
          </a>
        </template>
      </div>
      <aside class="panel pad sticky course-detail-progress">
        <div class="course-progress-heading"><h2>学习进度</h2><strong>{{ model.progress }}%</strong></div>
        <ProgressBar :value="model.progress" label="课程学习进度" />
        <div class="course-progress-task">
          <template v-if="model.task">
            <p class="footnote">{{ model.task.source }} 指派 · {{ model.task.due }} 截止</p>
            <p class="footnote">{{ taskState() }}</p>
          </template>
          <p v-else class="footnote">自主选修 · 无截止日期</p>
        </div>
        <Button variant="primary" :href="action.href"><span v-html="icon('play')" />{{ action.label }}</Button>
        <div v-if="model.quiz" class="actions course-social-actions">
          <Button data-act="quiz-open" :data-id="model.course.id"><span v-html="icon('task')" />课程测验</Button>
        </div>
      </aside>
    </div>
  </template>
</template>
