<script setup lang="ts">
import { computed,ref,reactive,onMounted,onBeforeUnmount,watch } from 'vue'
import { academyApi } from '../api/client'
import { uploadResource,videoDuration } from '../api/upload'
import { useSessionStore } from '../stores/session'
import { onBeforeRouteLeave } from 'vue-router'
import type {ResourceItem,ResourcePreview,ResourceCatalog} from '../api/types'
import {filterResources,resourceLabel,resourceStates} from '../domain/resources'
import PageHeader from '../components/PageHeader.vue'
import UiButton from '../components/UiButton.vue'
import UiSearch from '../components/UiSearch.vue'
import UiHeadFilter from '../components/UiHeadFilter.vue'
import UiCell from '../components/UiCell.vue'
import UiRowActions from '../components/UiRowActions.vue'
import UiPagination from '../components/UiPagination.vue'
import UiDialog from '../components/UiDialog.vue'
import UiDialogFooter from '../components/UiDialogFooter.vue'
import UiField from '../components/UiField.vue'
import UiSelect from '../components/UiSelect.vue'
import UiBanner from '../components/UiBanner.vue'
import EmptyState from '../components/EmptyState.vue'
import ResourceCategories from '../components/ResourceCategories.vue'
const session=useSessionStore()
const manageCategories=ref(false)
const filePicker=ref<HTMLInputElement>(),uploading=ref(false),uploadMessage=ref(''),uploadPercent=ref(0),uploadIssues=ref<{name:string;reason:string}[]>([])
const supportsConversion=computed(()=>Boolean(session.snapshot?.supportsConversion))
let uploadController:AbortController|undefined
onBeforeRouteLeave(()=>!uploading.value || window.confirm('课件正在上传，离开会中断当前上传。是否继续？'))
async function uploadFiles(event:Event){
  const input=event.target as HTMLInputElement,files=Array.from(input.files||[]);input.value=''
  if(!files.length||uploading.value)return
  const request=new AbortController();uploadController=request;uploading.value=true;uploadIssues.value=[];uploadPercent.value=0
  let done=0,failed=0;const known=new Set(items.value.map(item=>item.filename.trim().toLowerCase()))
  try{
    for(const [index,file] of files.entries()){
      if(request.signal.aborted)break
      uploadMessage.value=`正在上传 ${index+1} / ${files.length} · ${file.name}`;uploadPercent.value=0
      const ext=file.name.split('.').pop()?.toLowerCase()||''
      try{
        if(!['mp4','webm','pptx',...(supportsConversion.value?['pdf']:[])].includes(ext))throw new Error('不支持的文件')
        if(file.size>(session.snapshot?.courseUploadMaxBytes||1024**3))throw new Error('超过上传上限')
        const duration=['mp4','webm'].includes(ext)&&!supportsConversion.value?await videoDuration(file):undefined
        await uploadResource(file,request.signal,percent=>{uploadPercent.value=percent},duration);done++
        const duplicate=file.name.trim().toLowerCase();if(known.has(duplicate))uploadIssues.value.push({name:file.name,reason:'同名文件已另外保存'});known.add(duplicate)
      }catch(reason){if(request.signal.aborted)break;failed++;uploadIssues.value.push({name:file.name,reason:(reason as Error).message})}
    }
    if(!request.signal.aborted){uploadMessage.value=`已上传 ${done} 个${failed?`，失败 ${failed} 个`:''}。`;await load()}
  }finally{uploading.value=false}
}
const items=ref<ResourceItem[]>([]),catalog=ref<ResourceCatalog>({categories:[],canManage:false}),filter=reactive({query:'',type:'',category:'',status:''})
const loading=ref(false),loaded=ref(false),error=ref(''),success=ref(''),page=ref(1)
const action=ref<'preview'|'rename'|'categorize'|'delete'|'queue'|null>(null),target=ref<ResourceItem|null>(null),busy=ref(false),dialogError=ref(''),filename=ref(''),category=ref(''),preview=ref<ResourcePreview|null>(null),previewPage=ref(0)
const rows=computed(()=>filterResources(items.value,filter)),pageRows=computed(()=>rows.value.slice((page.value-1)*8,page.value*8))
const categoryChoices=computed(()=>[{value:'',label:'分类'},{value:'none',label:'未分类'},...catalog.value.categories.map(item=>({value:item.id,label:item.name}))])
const statusChoices=[{value:'',label:'状态'},...Object.entries(resourceStates).map(([value,label])=>({value,label}))]
const active=computed(()=>items.value.filter(item=>item.attachable&&['queued','working','failed'].includes(item.storage)))
let controller:AbortController|undefined,previewController:AbortController|undefined,timer:ReturnType<typeof setInterval>|undefined
function protectUpload(event:BeforeUnloadEvent){if(uploading.value){event.preventDefault();event.returnValue=''}}
watch(categoryChoices, choices => {
  if (!choices.some(item => item.value === filter.category)) filter.category = ''
})
watch(filter,()=>{page.value=1});watch(()=>rows.value.length,count=>{page.value=Math.min(page.value,Math.max(1,Math.ceil(count/8)))})
async function load(){
  // A completed edit must supersede an earlier conversion poll.
  controller?.abort()
  const request=new AbortController();controller=request;loading.value=true;error.value=''
  try {
    const [files, categories] = await Promise.all([
      academyApi.library(request.signal), academyApi.libraryCategories(request.signal),
    ])
    if (request.signal.aborted) return
    items.value = files
    catalog.value = categories
    loaded.value = true
  }
  catch(reason){if(!request.signal.aborted)error.value=(reason as Error).message}finally{if(!request.signal.aborted)loading.value=false}
}
onMounted(()=>{window.addEventListener('beforeunload',protectUpload);void load();timer=setInterval(()=>{if(!loading.value&&!action.value&&!busy.value&&!uploading.value&&!manageCategories.value&&items.value.some(item=>['queued','working'].includes(item.storage)))void load()},5000)})
onBeforeUnmount(()=>{window.removeEventListener('beforeunload',protectUpload);controller?.abort();previewController?.abort();uploadController?.abort();if(timer)clearInterval(timer)})
function close(){previewController?.abort();action.value=null;preview.value=null}
async function open(kind:NonNullable<typeof action.value>,item:ResourceItem){
  target.value=item;action.value=kind;dialogError.value='';filename.value=item.filename.replace(/\.[^.]+$/,'');category.value=item.category||'';preview.value=null;previewPage.value=0
  if(kind!=='preview'||item.mime.startsWith('video/'))return
  const request=new AbortController();previewController=request
  try{const result=await academyApi.resource(item.id,request.signal);if(!request.signal.aborted)preview.value=result}catch(reason){if(!request.signal.aborted)dialogError.value=(reason as Error).message}
}
async function submit(){if(!target.value||busy.value||!action.value)return;busy.value=true;dialogError.value='';success.value=''
  try{const id=target.value.id;switch(action.value){case 'rename':await academyApi.renameResource(id,filename.value);break;case 'categorize':await academyApi.categorizeResource(id,category.value);break;case 'delete':await academyApi.deleteResource(id);break;case 'queue':await academyApi.queueResource(id);break;default:return}success.value='资源已更新。';close();await load()}
  catch(reason){dialogError.value=(reason as Error).message}finally{busy.value=false}
}
const title=computed(()=>action.value==='preview'?target.value?.filename||'资源预览':({rename:'重命名',categorize:'设置分类',delete:'删除资源',queue:'加入转换队列'})[action.value as 'rename'|'categorize'|'delete'|'queue']||'资源')
const videoSource=computed(()=>target.value?(target.value.direct?`/api/media/${encodeURIComponent(target.value.id)}`:target.value.storage==='ready'?`/api/stream/${encodeURIComponent(target.value.id)}/standard.mp4`:''):'')
</script>
<template><PageHeader title="资源库" description="整理课件与素材，查看文件状态和课程引用。"><UiButton primary icon="plus" :disabled="uploading||loading" @click="filePicker?.click()">批量上传</UiButton></PageHeader><UiBanner v-if="error" tone="danger">{{error}} <UiButton @click="load">重试</UiButton></UiBanner><UiBanner v-if="success">{{success}}</UiBanner><UiBanner v-if="active.length">{{active.filter(item=>item.storage==='working').length}} 个正在转换 · {{active.filter(item=>item.storage==='queued').length}} 个排队 · {{active.filter(item=>item.storage==='failed').length}} 个失败</UiBanner>
<section class="panel pad resource-panel"><div class="resource-panel-head"><div class="sec-title"><h2>课件与素材 <span v-if="loaded" class="count">{{rows.length}}</span></h2></div><div class="library-toolbar-actions"><UiSearch v-model="filter.query" label="搜索文件名"/><UiButton v-if="catalog.canManage" :disabled="loading||uploading" @click="manageCategories=true">管理分类</UiButton><input ref="filePicker" type="file" hidden multiple :accept="supportsConversion?'.mp4,.webm,.pptx,.pdf':'.mp4,.webm,.pptx'" @change="uploadFiles"/></div></div><div v-if="uploadMessage" class="library-upload-result" role="status"><div class="library-upload-head"><b>{{uploadMessage}}</b><button v-if="!uploading" type="button" class="linkbtn" @click="uploadMessage='';uploadIssues=[]">关闭</button></div><div v-if="uploading" class="library-upload-track" role="progressbar" :aria-valuenow="uploadPercent" aria-valuemin="0" aria-valuemax="100"><i :style="{width:uploadPercent+'%'}"/></div><ul v-if="uploadIssues.length"><li v-for="(issue,index) in uploadIssues" :key="index"><span>{{issue.name}}</span><em>{{issue.reason}}</em></li></ul></div><p v-if="loading&&!loaded" role="status" class="footnote">正在加载…</p>
<div v-if="loaded&&items.length" class="library-table"><div class="tablewrap"><table class="mobile-table mobile-library" role="table"><thead><tr><th>序号</th><th><UiHeadFilter v-model="filter.type" label="文件" :choices="[{value:'',label:'文件'},{value:'video',label:'视频'},{value:'slides',label:'课件'}]" :active="!!filter.type" library/></th><th><UiHeadFilter v-model="filter.category" label="分类" :choices="categoryChoices" :active="!!filter.category" library/></th><th><UiHeadFilter v-model="filter.status" label="状态" :choices="statusChoices" :active="!!filter.status" library/></th><th>引用课程</th><th>上传信息</th><th>操作</th></tr></thead><tbody><tr v-for="(item,index) in pageRows" :key="item.id" role="row"><UiCell>{{(page-1)*8+index+1}}</UiCell><UiCell><strong class="library-name" :title="item.filename">{{item.filename}}</strong>
<small class="file-meta">{{ (item.size / 1024 / 1024).toFixed(1) }} MB</small></UiCell><UiCell label="分类">{{item.categoryName||'—'}}</UiCell><UiCell><span class="chip" :class="item.direct||item.quickPreview||item.storage==='ready'?'success':['queued','working','failed'].includes(item.storage)?'amber':'neutral'">{{resourceLabel(item)}}</span></UiCell><UiCell label="引用课程"><RouterLink v-for="course in item.courses" :key="course.id" class="linkbtn" :to="{name:'admin-course-detail',params:{id:course.id}}">{{course.title}} </RouterLink><span v-if="!item.courses.length">—</span></UiCell><UiCell label="上传信息">
  {{ item.ownerName || '—' }}
  <small class="file-meta">{{ item.created ? new Date(item.created).toLocaleString('zh-CN') : '—' }}</small>
</UiCell><UiCell class="library-actions"><UiButton @click="open('preview',item)">预览</UiButton><UiRowActions :label="item.filename"><a class="btn" :href="`/api/media/${encodeURIComponent(item.id)}?download=1`" download>下载</a><UiButton v-if="item.canRename" @click="open('rename',item)">改名</UiButton><UiButton @click="open('categorize',item)">分类</UiButton><UiButton v-if="supportsConversion&&item.attachable&&['original','direct','failed','working'].includes(item.storage)" @click="open('queue',item)">{{item.storage==='working'?'重新排队':'转换 / 重试'}}</UiButton><UiButton v-if="item.deletable" danger @click="open('delete',item)">删除</UiButton></UiRowActions></UiCell></tr><tr v-if="!rows.length"><td colspan="7" class="library-none">没有符合筛选条件的资源。</td></tr></tbody></table></div><UiPagination :page="page" :total="rows.length" :page-size="8" @change="page=$event"/></div><EmptyState v-else-if="loaded" message="暂无资源。上传课件或素材后，可在这里管理文件。"/></section>
<ResourceCategories v-if="manageCategories" :catalog="catalog" @close="manageCategories=false" @updated="load" /><UiDialog v-if="action&&target" :title="title" :busy="busy" @close="close"><template v-if="action==='preview'"><UiBanner v-if="dialogError" tone="danger">{{dialogError}}</UiBanner><template v-else-if="target.mime.startsWith('video/')"><video v-if="videoSource" class="library-preview-video" :src="videoSource" controls playsinline preload="metadata"/><p class="footnote">{{ resourceLabel(target) }}</p>
<p v-if="!videoSource" class="footnote">{{ target.storage === 'queued' || target.storage === 'working' ? '视频转换完成后即可预览。' : '暂时无法在线播放。可关闭预览，在“更多”中下载原文件。' }}</p></template><template v-else-if="preview?.slides?.length"><div class="library-preview"><div class="library-preview-stage"><img v-if="target.storage==='ready'" class="library-preview-page" :src="`/api/stream/${encodeURIComponent(target.id)}/page-${previewPage+1}.jpg`" :alt="`第 ${previewPage+1} 页`"/><template v-else-if="preview.pptImages?.[previewPage]"><img v-for="n in preview.pptImages[previewPage]" :key="n" class="library-preview-page" :src="`/api/slide-image/${encodeURIComponent(target.id)}/${previewPage}/${n-1}`" alt=""/></template><div v-else class="library-preview-text"><p v-for="(line,index) in preview.slides[previewPage]" :key="index">{{line}}</p></div></div><div class="actions"><UiButton :disabled="previewPage===0" @click="previewPage--">上一页</UiButton><span class="meta">{{previewPage+1}} / {{preview.slides.length}}</span><UiButton :disabled="previewPage+1>=preview.slides.length" @click="previewPage++">下一页</UiButton></div></div></template><p v-else class="footnote">{{preview?'暂无可预览内容。':'正在加载…'}}</p></template>
<form v-else @submit.prevent="submit"><UiField v-if="action==='rename'" label="文件名" hint="扩展名会自动保留。"><input v-model="filename" maxlength="180" required/></UiField><UiField v-else-if="action==='categorize'" label="分类"><UiSelect v-model="category" aria-label="分类" :options="[{value:'',label:'未分类'},...catalog.categories.map(item => ({ value: item.id, label: item.name }))]"/></UiField><div v-else class="confirmation-impact"><strong>{{target.filename}}</strong><p>{{action==='delete'?'删除后无法恢复。仅未被课程、草稿及回收站引用的资源可删除。':'将文件加入转换队列，正在处理的步骤结束后重新排队。'}}</p></div><UiBanner v-if="dialogError" tone="danger">{{dialogError}}</UiBanner><UiDialogFooter :label="action==='delete'?'确认删除':action==='queue'?'确认转换':'保存'" :busy="busy" :danger="action==='delete'" @cancel="close"/></form></UiDialog></template>
