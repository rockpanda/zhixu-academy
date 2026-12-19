<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { AcademyState, Chapter, Course, Rendition } from '../api/types'
import { formatVideoTime, selectVideoSource } from '../domain/study'
import LearningWatermark from './LearningWatermark.vue'
import UiIcon from './UiIcon.vue'
import UiSelect from './UiSelect.vue'

const props = defineProps<{
  course: Course
  chapter: Chapter
  rendition?: Rendition
  siteSettings?: AcademyState['siteSettings']
  chapterPercent: number
  resumePosition: number
}>()

const emit = defineEmits<{
  sample: []
  metadata: [duration: number]
  flush: []
  seeking: []
  seeked: [currentTime: number]
  play: [currentTime: number]
  error: [message: string]
}>()

const stageRef = ref<HTMLElement | null>(null)
const videoRef = ref<HTMLVideoElement | null>(null)

const allowDownload = computed(() => Boolean(props.course.download && props.siteSettings?.videoDownload !== false))
const controlsList = computed(() =>
  allowDownload.value ? 'nofullscreen noremoteplayback' : 'nodownload nofullscreen noremoteplayback',
)
const qualityOptions = computed(() => {
  if (!props.rendition?.quality) return []
  const items: { value: string; label: string }[] = []
  if (props.rendition.direct) items.push({ value: 'original', label: '原画' })
  items.push({ value: 'auto', label: '自动' }, { value: 'standard', label: '标清' }, { value: 'high', label: '高清' })
  return items
})

const selectedSpeed = ref(1)
const selectedQuality = ref(props.rendition?.quality ? (props.rendition.direct ? 'original' : 'auto') : '')
const paused = ref(true)
const duration = ref(0)
const currentTime = ref(0)
const muted = ref(false)
const volume = ref(100)
const hasCaptions = ref(false)
const captionsShowing = ref(false)
const touchControls = ref(false)
const toolbarReady = ref(false)

let pendingResume = props.resumePosition || 0
let resumePlaying = false

const seekProgress = computed(() => (duration.value > 0 ? (100 * currentTime.value) / duration.value : 0))
const timeLabel = computed(() => {
  const now = formatVideoTime(currentTime.value)
  const total = duration.value > 0 ? formatVideoTime(duration.value) : '—'
  return `${now} / ${total}`
})

function findCaptionTrack(video: HTMLVideoElement): TextTrack | undefined {
  return Array.from(video.textTracks).find(track => track.kind === 'captions' || track.kind === 'subtitles')
}

function syncPlay() {
  const video = videoRef.value
  if (!video) return
  paused.value = video.paused || video.ended
}

function syncTime() {
  const video = videoRef.value
  if (!video) return
  const validDuration = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 0
  duration.value = validDuration
  currentTime.value = validDuration ? Math.min(video.currentTime, validDuration) : 0
}

function syncVolume() {
  const video = videoRef.value
  if (!video) return
  const silent = video.muted || !video.volume
  muted.value = silent
  volume.value = silent ? 0 : Math.round(video.volume * 100)
}

function syncCaptions() {
  const video = videoRef.value
  if (!video) return
  const track = findCaptionTrack(video)
  hasCaptions.value = Boolean(track)
  captionsShowing.value = track?.mode === 'showing'
}

function togglePlay() {
  const video = videoRef.value
  if (!video) return
  if (video.paused || video.ended) void video.play().catch(() => {})
  else video.pause()
}

function onSeekInput(event: Event) {
  const video = videoRef.value
  if (!video || !duration.value) return
  const value = Number((event.target as HTMLInputElement).value)
  video.currentTime = value
  currentTime.value = value
}

function toggleMute() {
  const video = videoRef.value
  if (!video) return
  const silent = video.muted || !video.volume
  if (silent && !video.volume) video.volume = 0.6
  video.muted = !silent
}

function onVolumeInput(event: Event) {
  const video = videoRef.value
  if (!video) return
  const value = Number((event.target as HTMLInputElement).value)
  video.volume = value / 100
  video.muted = !video.volume
  syncVolume()
}

function onSpeedChange() {
  const video = videoRef.value
  if (!video) return
  video.defaultPlaybackRate = video.playbackRate = selectedSpeed.value
}

function onQualityChange() {
  const video = videoRef.value
  if (!video) return
  pendingResume = video.currentTime
  resumePlaying = !video.paused
  applySource()
  emit('flush')
}

function toggleCaptions() {
  const video = videoRef.value
  if (!video) return
  const track = findCaptionTrack(video)
  if (track) track.mode = track.mode === 'showing' ? 'disabled' : 'showing'
  syncCaptions()
}

async function toggleFullscreen() {
  const stage = stageRef.value
  if (!stage) return
  touchControls.value = false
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

function onStagePointerUp(event: PointerEvent) {
  const stage = stageRef.value
  if (!stage || event.pointerType !== 'touch') return
  if (!stage.matches(':fullscreen, .media-full-window')) return
  const target = event.target as Element | null
  if (!target?.closest('.video-toolbar') || target.classList.contains('video-toolbar')) {
    touchControls.value = !touchControls.value
  }
}

function applySource() {
  const video = videoRef.value
  if (!video) return
  const canPlayHls = Boolean(video.canPlayType('application/vnd.apple.mpegurl'))
  const source = selectVideoSource(props.chapter, selectedQuality.value, canPlayHls)
  if (source) video.src = source
}

function onLoadedMetadata() {
  const video = videoRef.value
  if (!video) return
  if (Number.isFinite(video.duration) && video.duration > 0) {
    video.currentTime = pendingResume >= video.duration - 0.5 ? 0 : Math.min(pendingResume, video.duration)
    emit('metadata', video.duration)
  }
  if (resumePlaying) {
    resumePlaying = false
    void video.play().catch(() => {})
  }
  syncTime()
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
  if (event.key === ' ') {
    if (target?.closest('button, a[href], summary, [role="button"], [role="combobox"]')) return
    event.preventDefault()
    if (!event.repeat) togglePlay()
  }
}

defineExpose({
  snapshotState() {
    const video = videoRef.value
    if (!video) return null
    return {
      currentTime: video.currentTime,
      duration: video.duration,
      playbackRate: video.playbackRate || 1,
      seeking: video.seeking,
      readyState: video.readyState,
    }
  },
})

onMounted(() => {
  const video = videoRef.value
  if (video) {
    for (const name of ['addtrack', 'removetrack', 'change']) {
      video.textTracks.addEventListener(name, syncCaptions)
    }
    syncPlay()
    syncTime()
    syncVolume()
    syncCaptions()
    video.controls = false
    toolbarReady.value = true
    applySource()
  }
  window.addEventListener('keydown', onKeyDown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeyDown)
  const video = videoRef.value
  if (video) {
    for (const name of ['addtrack', 'removetrack', 'change']) {
      video.textTracks.removeEventListener(name, syncCaptions)
    }
    video.pause()
    video.removeAttribute('src')
    video.load()
  }
})
</script>

<template>
  <div
    ref="stageRef"
    class="video-stage"
    :class="{ 'video-touch-controls': touchControls }"
    data-media-stage
    @pointerup="onStagePointerUp"
  >
    <div class="watermarked-media" @contextmenu.prevent>
      <video
        id="video"
        ref="videoRef"
        controls
        playsinline
        preload="metadata"
        :controlslist="controlsList"
        disablepictureinpicture
        disableremoteplayback
        @loadedmetadata="onLoadedMetadata"
        @play="syncPlay(); emit('play', videoRef?.currentTime || 0)"
        @pause="syncPlay(); emit('sample'); emit('flush')"
        @ended="syncPlay(); emit('sample'); emit('flush')"
        @emptied="syncPlay(); syncTime()"
        @durationchange="syncTime"
        @timeupdate="syncTime(); emit('sample')"
        @seeking="emit('seeking')"
        @seeked="syncTime(); emit('seeked', videoRef?.currentTime || 0)"
        @volumechange="syncVolume"
        @error="emit('error', '视频暂时无法播放，请重新打开章节或检查上传文件')"
      >
        <track
          v-if="chapter.captions"
          kind="subtitles"
          label="课程字幕"
          srclang="zh"
          :src="`/api/media/${encodeURIComponent(chapter.captions)}`"
        />
      </video>
      <LearningWatermark />
    </div>
    <div class="video-toolbar" role="group" aria-label="视频播放控制" :hidden="!toolbarReady">
      <input
        class="video-seek"
        data-video-control="seek"
        type="range"
        min="0"
        :max="duration"
        :value="currentTime"
        step="any"
        aria-label="播放进度"
        :aria-valuetext="timeLabel"
        :style="{ '--seek-progress': `${seekProgress}%` }"
        :disabled="!duration"
        @input="onSeekInput"
      />
      <div class="video-toolbar-row">
        <div class="video-transport">
          <button
            class="video-icon-button"
            type="button"
            data-video-control="play"
            :aria-label="paused ? '播放' : '暂停'"
            aria-keyshortcuts="Space"
            :title="paused ? '播放（空格）' : '暂停（空格）'"
            @click="togglePlay"
          >
            <UiIcon :name="paused ? 'play' : 'pause'" />
          </button>
          <span class="video-time" data-video-control="time">{{ timeLabel }}</span>
          <span class="video-learning-progress">本节学习进度 <strong id="lesson-video-progress">{{ chapterPercent }}%</strong></span>
        </div>
        <div class="video-controls">
          <div class="video-audio">
            <button
              class="video-icon-button"
              type="button"
              data-video-control="mute"
              :aria-label="muted ? '取消静音' : '静音'"
              :title="muted ? '取消静音' : '静音'"
              @click="toggleMute"
            >
              <UiIcon :name="muted ? 'mute' : 'volume'" />
            </button>
            <input
              class="video-volume"
              data-video-control="volume"
              type="range"
              min="0"
              max="100"
              :value="volume"
              aria-label="音量"
              @input="onVolumeInput"
            />
          </div>
          <label class="video-setting">
            倍速
            <UiSelect
              id="speed"
              :model-value="selectedSpeed"
              variant="video"
              align="right"
              aria-label="播放倍速"
              :options="[0.75, 1, 1.25, 1.5, 2].map(rate => ({ value: rate, label: `${rate}×` }))"
              @update:model-value="selectedSpeed = Number($event); onSpeedChange()"
            />
          </label>
          <label v-if="qualityOptions.length" class="video-setting">
            清晰度
            <UiSelect
              id="video-quality"
              :model-value="selectedQuality"
              variant="video"
              align="right"
              aria-label="视频清晰度"
              :options="qualityOptions"
              @update:model-value="selectedQuality = String($event); onQualityChange()"
            />
          </label>
          <button
            class="video-caption"
            type="button"
            data-video-control="captions"
            :aria-pressed="captionsShowing"
            :hidden="!hasCaptions"
            @click="toggleCaptions"
          >
            字幕
          </button>
          <button type="button" class="video-fullscreen" data-act="fullscreen" @click="toggleFullscreen">
            <UiIcon name="expand" />
            <span class="video-enter-fullscreen">全屏</span>
            <span class="video-exit-fullscreen">退出全屏</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
