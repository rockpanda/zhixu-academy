<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import Button from "./Button.vue";
import { icon } from "../icons.js";

const props = defineProps({
  courses: { type: Array, default: () => [] },
});

const index = ref(0);
let timer = 0;

const course = computed(() => props.courses[index.value] || null);
const art = computed(() => (course.value ? window.zhixu.courseArt(course.value) : ""));

function normalized(text) {
  return String(text || "").normalize("NFKC").toLowerCase().replace(/[\p{P}\s]/gu, "");
}

const detail = computed(() => {
  const item = course.value;
  if (!item) return "";
  const intro = item.intro?.trim() || "";
  const title = normalized(item.title);
  const chapters = [...new Set(item.chapters.map((chapter) => chapter.title.trim()).filter((name) => name && normalized(name) !== title))].slice(0, 2);
  if (intro && normalized(intro) !== title) return intro;
  return chapters.length ? `课程内容包括${chapters.join("、")}。` : "";
});

const metadata = computed(() => {
  const item = course.value;
  if (!item) return [];
  const learners = window.zhixu.state.courseStats?.[item.id]?.started;
  const length = window.zhixu.courseVideoLength(item);
  return [item.author && `${item.author} 主讲`, `${item.chapters.length} 个章节`, length, learners > 0 ? `${learners} 人已学习` : ""].filter(Boolean);
});

const href = computed(() => (course.value ? window.zhixu.courseLink(course.value) : "#/courses"));

function show(next) {
  const count = props.courses.length;
  if (!count) return;
  index.value = (next + count) % count;
  window.zhixu.transient.hero = index.value;
  window.zhixu.refreshArt();
  window.zhixu.refreshCourseCovers();
}

function stopped() {
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hero = document.querySelector(".overview .hero");
  const legacyDialog = document.getElementById("dialog");
  return document.hidden || motion || hero?.matches(":hover") || hero?.contains(document.activeElement) || legacyDialog?.open;
}

onMounted(() => {
  index.value = props.courses.length ? (window.zhixu.transient.hero || 0) % props.courses.length : 0;
  timer = window.setInterval(() => {
    if (props.courses.length < 2 || stopped()) return;
    show(index.value + 1);
  }, 6000);
});
onBeforeUnmount(() => window.clearInterval(timer));
watch(() => props.courses.length, (count) => {
  if (count) index.value %= count;
});
</script>

<template>
  <section v-if="course" class="hero" aria-label="本期精选">
    <div class="hero-art" aria-hidden="true" v-html="art" />
    <div class="hero-content">
      <span class="hero-tag"><span v-html="icon('spark')" />本期精选</span>
      <h2>{{ course.title }}</h2>
      <p class="hero-desc">{{ detail }}</p>
      <div class="hero-meta"><span v-for="item in metadata" :key="item">{{ item }}</span></div>
      <Button variant="primary" :href="href"><span v-html="icon('book')" />查看课程</Button>
    </div>
    <div v-if="courses.length > 1" class="hero-pager" role="group" aria-label="切换精选课程">
      <button type="button" class="hero-arrow" aria-label="上一门精选课程" @click="show(index - 1)">
        <span v-html="icon('left')" />
      </button>
      <button
        v-for="(item, itemIndex) in courses"
        :key="item.id"
        type="button"
        class="hero-dot"
        :class="{ sel: itemIndex === index }"
        :aria-current="itemIndex === index"
        :aria-label="`精选课程 ${itemIndex + 1}，${item.title}`"
        @click="show(itemIndex)"
      ><i /></button>
      <button type="button" class="hero-arrow" aria-label="下一门精选课程" @click="show(index + 1)">
        <span v-html="icon('chevr')" />
      </button>
    </div>
  </section>
</template>
