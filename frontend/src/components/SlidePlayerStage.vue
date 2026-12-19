<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { Chapter, Course, Rendition } from '../api/types'
import LearningWatermark from './LearningWatermark.vue'
import UiIcon from './UiIcon.vue'

const props = defineProps<{
  course: Course
  chapter: Chapter
  rendition?: Rendition
  page: number
  chapterPercent: number
  readPagesCount: number
}>()

const emit = defineEmits<{
  changePage: [nextPage: number]
}>()

const stageRef = ref<HTMLElement | null>(null)
const slides = computed(() => props.chapter.slides || [])
const currentSlide = computed(() => slides.value[props.page] || [])
const encodedAsset = computed(() => (props.chapter.asset ? encodeURIComponent(props.chapter.asset) : ''))
const useRenderedSlide = computed(() =>
  Boolean(encodedAsset.value && props.rendition?.kind === 'slides' && props.page < (props.rendition.pages || 0)),
)
const pptImageCount = computed(() =>
  encodedAsset.value && !useRenderedSlide.value ? props.chapter.pptImages?.[props.page] || 0 : 0,
)

const slideRuleText = computed(() =>
  slides.value.length
    ? `本节学习进度 ${props.chapterPercent}% · 已读 ${props.readPagesCount} / ${slides.value.length} 页`
    : `每页阅读 ${props.course.dwell} 秒后计入完成。可用 ← → 或 PageUp / PageDown 翻页。`,
)

async function toggleFullscreen() {
  const stage = stageRef.value
  if (!stage) return
  if (document.fullscreenElement === stage) {
    await document.exitFullscreen()
    return
  }
  if (stage.classList.contains('media-full-window')) {
    stage.classList.remove('media-full-window')
    return
  }
  if (stage.requestFullscreen) {
    try {
      await stage.requestFullscreen()
      return
    } catch {
      // Fallback to in-window fullscreen when native fullscreen is blocked.
    }
  }
  stage.classList.add('media-full-window')
}

function onKeyDown(event: KeyboardEvent) {
  if (event.key === 'Escape' && stageRef.value?.classList.contains('media-full-window')) {
    event.preventDefault()
    stageRef.value.classList.remove('media-full-window')
    return
  }
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return
  if (document.querySelector('dialog[open]')) return
  const target = event.target instanceof Element ? event.target : null
  if (target?.closest('input, textarea, select, [contenteditable]:not([contenteditable="false"])')) return
  const next = event.key === 'ArrowRight' || event.key === 'PageDown'
  const prev = event.key === 'ArrowLeft' || event.key === 'PageUp'
  if (!next && !prev) return
  event.preventDefault()
  const delta = next ? 1 : -1
  const targetPage = Math.max(0, Math.min(props.page + delta, Math.max(0, slides.value.length - 1)))
  if (targetPage !== props.page) emit('changePage', targetPage)
}

onMounted(() => window.addEventListener('keydown', onKeyDown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeyDown))
</script>

<template>
  <div ref="stageRef" id="slide-stage" class="slide-stage" data-media-stage>
    <div class="watermarked-media" @contextmenu.prevent>
      <div id="deck" class="deck">
        <img
          v-if="useRenderedSlide"
          class="rendered-slide"
          :src="`/api/stream/${encodedAsset}/page-${page + 1}.jpg`"
          :alt="`第 ${page + 1} 页课件`"
          draggable="false"
        />
        <template v-else-if="currentSlide.length">
          <small>知序学堂 / {{ course.category }}</small>
          <h2>{{ currentSlide[0] }}</h2>
          <p v-if="currentSlide.length > 1">
            <template v-for="(line, index) in currentSlide.slice(1)" :key="index">
              <br v-if="index > 0" />{{ line }}
            </template>
          </p>
          <div v-if="pptImageCount" class="slide-pictures">
            <img
              v-for="n in pptImageCount"
              :key="n"
              :src="`/api/slide-image/${encodedAsset}/${page}/${n - 1}`"
              :alt="`第 ${page + 1} 页插图 ${n}`"
              draggable="false"
            />
          </div>
        </template>
        <p v-else class="footnote">当前课件暂无内容。</p>
      </div>
      <LearningWatermark />
    </div>
    <div class="media-bar">
      <div class="pages">
        <button
          class="iconbtn"
          type="button"
          data-act="slide-prev"
          aria-label="上一页"
          :disabled="page <= 0"
          @click="emit('changePage', Math.max(0, page - 1))"
        >
          <UiIcon name="left" />
        </button>
        <span id="page-num">{{ slides.length ? `${page + 1} / ${slides.length}` : '0 / 0' }}</span>
        <button
          class="iconbtn"
          type="button"
          data-act="slide-next"
          aria-label="下一页"
          :disabled="page + 1 >= slides.length"
          @click="emit('changePage', Math.min(slides.length - 1, page + 1))"
        >
          <UiIcon name="chevr" />
        </button>
      </div>
      <button type="button" class="btn slide-fullscreen" data-act="fullscreen" @click="toggleFullscreen">
        <UiIcon name="expand" />
        <span class="slide-enter-fullscreen">全屏</span>
        <span class="slide-exit-fullscreen">退出全屏</span>
      </button>
    </div>
  </div>
  <p id="slide-rule" class="footnote">{{ slideRuleText }}</p>
</template>
