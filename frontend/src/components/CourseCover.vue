<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import type { Course, AcademyState } from '../api/types'
import { coverSources } from '../domain/courses'
const props = defineProps<{ course: Course; state: AcademyState; featured?: boolean }>()
const sources = computed(() => coverSources(props.state,props.course))
const index = ref(0)
const canvas = ref<HTMLCanvasElement>()
const artwork = window as Window & { paintArt?: (canvas: HTMLCanvasElement) => void }
let observer: ResizeObserver | undefined
function paint() { if (canvas.value) artwork.paintArt?.(canvas.value) }
watch(sources, () => { index.value = 0 })
watch(() => props.course.art, paint)
onMounted(() => { paint(); if (canvas.value) { observer = new ResizeObserver(paint); observer.observe(canvas.value) } })
onBeforeUnmount(() => observer?.disconnect())
</script>
<template>
  <canvas ref="canvas" :data-art="course.art || 'cloud'" aria-hidden="true" />
  <img v-if="sources[index]" :key="sources[index]" class="course-cover-photo" :src="sources[index]" alt="" loading="lazy" @error="index++" />
  <span v-if="featured && course.featured" class="cover-featured">精选</span>
</template>
