<script setup lang="ts">
import type { Course, AcademyState } from '../api/types'
import UiIcon from './UiIcon.vue'
import CourseCover from './CourseCover.vue'
defineProps<{ course: Course; state: AcademyState; context: string; featured?: boolean }>()
</script>
<template>
  <div class="cover"><CourseCover :course="course" :state="state" :featured="featured" /></div>
  <div class="coursebody"><div class="tinyrow"><span>{{course.category}}</span><span>·</span><span>{{context}}</span></div><h3 class="cardname">{{course.title}}</h3><div class="coursebottom"><span class="withicon"><UiIcon name="user" />{{course.author || '讲师未填写'}}</span><span class="withicon"><UiIcon name="layers" />{{course.chapters.length}} 个章节</span></div></div>
</template>
