<script setup lang="ts">
import {computed,ref,onBeforeUnmount} from 'vue'
import type {Course,AcademyState} from '../api/types'
import {uploadResource} from '../api/upload'
import {captureFrame} from '../domain/videoFrame'
import CourseCover from './CourseCover.vue'
import UiDialog from './UiDialog.vue'
import UiField from './UiField.vue'
import UiSelect from './UiSelect.vue'
import UiButton from './UiButton.vue'
import UiBanner from './UiBanner.vue'
const props=defineProps<{course:Course;state:AcademyState}>(),emit=defineEmits<{close:[];change:[id:string|undefined]}>()
const videos=computed(()=>props.course.chapters.filter(chapter=>chapter.kind==='video')),chosen=ref(videos.value[0]?.id||''),seconds=ref(''),busy=ref(false),error=ref(''),file=ref<HTMLInputElement>()
const controller=new AbortController();onBeforeUnmount(()=>controller.abort())
async function upload(source:File){if(busy.value)return;busy.value=true;error.value='';try{if(!/\.(jpe?g|png|webp)$/i.test(source.name)||source.size>5*1024*1024)throw new Error('请选择 5 MB 以内的 JPG、PNG 或 WebP。');const result=await uploadResource(source,controller.signal,()=>{});emit('change',result.id)}catch(reason){if(!controller.signal.aborted)error.value=(reason as Error).message}finally{busy.value=false}}
function pick(event:Event){const input=event.target as HTMLInputElement,source=input.files?.[0];input.value='';if(source)void upload(source)}
async function capture(){const chapter=videos.value.find(chapter=>chapter.id===chosen.value);if(!chapter||busy.value)return;const time=seconds.value.trim()===''?undefined:Number(seconds.value);if(time!==undefined&&(!Number.isFinite(time)||time<0)){error.value='请输入有效的时间（秒）。';return}busy.value=true;error.value='';try{const src=chapter.asset?`/api/media/${encodeURIComponent(chapter.asset)}`:chapter.src?'/'+chapter.src:'';if(!src)throw new Error('视频资源不可用。');const blob=await captureFrame(src,time);const result=await uploadResource(new File([blob],'course-frame.jpg',{type:'image/jpeg'}),controller.signal,()=>{});emit('change',result.id)}catch(reason){if(!controller.signal.aborted)error.value=(reason as Error).message}finally{busy.value=false}}
</script>
<template><UiDialog title="设置课程封面" :busy="busy" @close="emit('close')"><div class="cover-editor"><div class="cover-editor-preview"><CourseCover :course="course" :state="state"/></div><div class="cover-editor-controls"><p class="footnote">可指定章节和时间抽帧，也可上传 JPG、PNG 或 WebP，最大 5 MB。</p><div v-if="videos.length" class="cover-frame-options"><UiField label="视频章节"><UiSelect v-model="chosen" aria-label="视频章节" :options="videos.map(ch => ({ value: ch.id, label: ch.title }))"/></UiField><UiField label="时间（秒）"><input v-model="seconds" type="number" min="0" step="any" placeholder="自动"/></UiField><UiButton :disabled="busy" @click="capture">从视频抽帧</UiButton></div><div class="actions tabsection"><UiButton icon="plus" :disabled="busy" @click="file?.click()">上传封面</UiButton><input ref="file" type="file" hidden accept=".jpg,.jpeg,.png,.webp" @change="pick"/><UiButton v-if="course.cover" :disabled="busy" @click="emit('change',undefined)">恢复默认封面</UiButton></div><p v-if="busy" class="footnote" role="status">正在准备封面…</p><UiBanner v-if="error" tone="danger">{{error}}</UiBanner></div></div></UiDialog></template>
