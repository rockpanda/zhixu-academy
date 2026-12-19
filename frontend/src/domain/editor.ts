import type { Chapter, Course, Snapshot, ResourcePreview } from '../api/types.ts'
import { todayShanghai } from './courses.ts'

export function newId(){return crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('')}
export function editingDepartments(snapshot:Snapshot,existing?:Course){
  const allowed=new Set<string>(),depts=snapshot.state.managedDepts?.length?snapshot.state.managedDepts:[snapshot.user.dept]
  for(const grant of snapshot.state.grants||[]){
    if(!grant.permissions.includes('course.edit'))continue
    if(grant.scope==='all')return snapshot.depts
    if(grant.scope==='department')depts.forEach(dept=>allowed.add(dept))
    if(grant.scope==='own'){allowed.add(snapshot.user.dept);if(existing)allowed.add(existing.dept)}
  }
  return snapshot.depts.filter(dept=>allowed.has(dept))
}
export function createDraft(snapshot:Snapshot,existing?:Course):Course{
  if(existing)return JSON.parse(JSON.stringify(snapshot.state.edits?.[existing.id]||existing)) as Course
  const rules=snapshot.state.siteSettings
  return {id:newId(),art:'cloud',title:'',author:snapshot.user.name,category:snapshot.subjects.includes('技术研发')?'技术研发':snapshot.subjects[0]||'',dept:editingDepartments(snapshot)[0]||snapshot.user.dept,intro:'',status:'草稿',visible:'全公司',owner:'me',date:todayShanghai(),revision:0,version:0,chapters:[],tags:[],download:false,threshold:rules?.threshold||90,dwell:rules?.dwell||2}
}
export function chapterFromResource(resource:ResourcePreview,asset:string,filename:string):Chapter{
  const title=filename.replace(/\.[^.]+$/,'').slice(0,100)
  const base={id:newId(),title,asset,filename}
  if(resource.kind==='video'&&resource.duration&&resource.duration>0)return {...base,kind:'video',duration:resource.duration,poster:resource.poster,captions:resource.captions}
  if(resource.kind==='slides'&&resource.slides?.length)return {...base,kind:'slides',slides:resource.slides,pptImages:resource.pptImages}
  throw new Error('资源尚无可用的章节信息。')
}
export function validateDraft(course:Course,publish:boolean):string{
  if(!course.title.trim()||course.title.trim().length>60)return '请填写课程名称（最多 60 字）。'
  if(!course.category||!course.dept||!course.visible)return '请选择课程分类、发布部门和可见范围。'
  if((course.tags?.length||0)>10)return '请最多选择 10 个课程标签。'
  if(course.chapters.length>200)return '最多可以添加 200 个章节。'
  if(course.chapters.some(chapter=>!chapter.title.trim()||chapter.title.trim().length>100))return '请填写有效的章节名称。'
  if(publish&&(!course.author.trim()||!course.intro.trim()||!course.chapters.length))return '发布前请补齐课程名称、主讲人、简介及至少一个章节。'
  return ''
}
