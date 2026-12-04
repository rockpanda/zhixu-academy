<script setup>
import { computed } from "vue";
import ProgressBar from "./ProgressBar.vue";
import { icon } from "../icons.js";

const props = defineProps({
  course: { type: Object, required: true },
  context: { type: String, default: "选修" },
  showLength: { type: Boolean, default: false },
  showProgress: { type: Boolean, default: false },
  progress: { type: Number, default: 0 },
  variant: { type: String, default: "tile" },
  href: { type: String, required: true },
  chapter: { type: String, default: "" },
  position: { type: String, default: "" },
});

const lengthLabel = computed(() => (props.showLength ? window.zhixu.courseVideoLength(props.course) : ""));
const art = computed(() => window.zhixu.courseArt(props.course));
</script>

<template>
  <a v-if="variant === 'resume'" class="resume" :href="href">
    <span class="resume-art" v-html="art" />
    <div class="grow">
      <h3 :title="course.title">{{ course.title }}</h3>
      <small class="meta resume-chapter" :title="chapter">{{ chapter }}</small>
      <small v-if="position" class="resume-position">{{ position }}</small>
    </div>
    <div class="resume-footer">
      <ProgressBar labeled :value="progress" label="学习进度" />
      <span class="resume-play"><span v-html="icon('play')" />继续</span>
    </div>
  </a>
  <a v-else class="course course-tile" :class="{ 'learning-course-tile': showProgress }" :href="href">
    <div class="cover">
      <span class="cover-art" v-html="art" />
      <span v-if="course.featured" class="cover-featured">精选</span>
      <span v-if="lengthLabel" class="cover-duration">{{ lengthLabel }}</span>
    </div>
    <div class="coursebody">
      <div class="tinyrow">
        <span>{{ course.category }}</span><span>·</span><span>{{ context }}</span>
      </div>
      <h3 class="cardname">{{ course.title }}</h3>
      <div class="coursebottom">
        <span class="withicon"><span v-html="icon('user')" />{{ course.author || "讲师未填写" }}</span>
        <span class="withicon"><span v-html="icon('layers')" />{{ course.chapters.length }} 个章节</span>
      </div>
      <div v-if="showProgress" class="learning-card-progress" :data-complete="progress === 100">
        <div><span>学习进度</span><strong>{{ progress }}%</strong></div>
        <progress max="100" :value="progress" aria-label="学习进度" />
      </div>
    </div>
  </a>
</template>
