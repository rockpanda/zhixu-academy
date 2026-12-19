<script setup lang="ts">
import {computed,ref} from 'vue'
import type {Chapter,AcademyState} from '../api/types'
import UiDialog from './UiDialog.vue'
import UiButton from './UiButton.vue'
const props=defineProps<{chapter:Chapter;state:AcademyState}>(),emit=defineEmits<{close:[]}>()
const page=ref(0)
const asset=computed(()=>props.chapter.asset?encodeURIComponent(props.chapter.asset):'')
const rendition=computed(()=>props.chapter.asset?props.state.renditions?.[props.chapter.asset]:undefined)
const videoSource=computed(()=>asset.value?(rendition.value?.kind==='video'?`/api/stream/${asset.value}/standard.mp4`:`/api/media/${asset.value}`):props.chapter.src?'/'+props.chapter.src:'')
</script>
<template><UiDialog :title="chapter.title" @close="emit('close')"><template v-if="chapter.kind==='video'"><video v-if="videoSource" class="library-preview-video" :src="videoSource" controls playsinline preload="metadata"><track v-if="chapter.captions" kind="subtitles" :src="`/api/media/${encodeURIComponent(chapter.captions)}`" srclang="zh" label="中文" default/></video><p class="footnote">视频预览不计入学习进度。</p></template><template v-else-if="chapter.slides?.length"><div class="library-preview"><div class="library-preview-stage"><img v-if="asset&&rendition?.kind==='slides'" class="library-preview-page" :src="`/api/stream/${asset}/page-${page+1}.jpg`" :alt="`第 ${page+1} 页`"/><template v-else-if="asset&&chapter.pptImages?.[page]"><img v-for="n in chapter.pptImages[page]" :key="n" class="library-preview-page" :src="`/api/slide-image/${asset}/${page}/${n-1}`" alt=""/></template><div v-else class="library-preview-text"><p v-for="(line,index) in chapter.slides[page]" :key="index">{{line}}</p></div></div><div class="actions"><UiButton :disabled="page===0" @click="page--">上一页</UiButton><span class="meta">{{page+1}} / {{chapter.slides.length}}</span><UiButton :disabled="page+1>=chapter.slides.length" @click="page++">下一页</UiButton></div></div></template><p v-else class="footnote">资源暂无可预览内容。</p></UiDialog></template>
