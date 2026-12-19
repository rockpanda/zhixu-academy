import test from 'node:test'
import assert from 'node:assert/strict'
import type {Course,Snapshot,ResourceItem} from '../src/api/types.ts'
import {filterCourses,progress,courseTask,catalogCounts,coverSources,managedCourse,legacyCourseLink} from '../src/domain/courses.ts'
import {filterResources,resourceLabel} from '../src/domain/resources.ts'
import {canAccessRoute} from '../src/domain/navigation.ts'
const sample:Course={id:'a',title:'云课程',author:'王老师',dept:'培训中心',category:'技术',tags:['云'],intro:'概述',status:'已发布',visible:'全公司',owner:'me',date:'2026-12-18',revision:1,chapters:[{id:'one',kind:'video',title:'视频',duration:100},{id:'two',kind:'slides',title:'课件',slides:[['内容']]}],threshold:90,dwell:2}
const snapshot:Snapshot={user:{id:'student',name:'学员',dept:'培训中心',role:'普通用户',roles:['普通用户']},state:{permissions:[],notices:[],courses:[sample,{...sample,id:'hidden',visible:'研发中心'},{...sample,id:'draft',status:'草稿'}],records:{'me:a:one':{ranges:[[0,50]]},'me:a:two':{done:true}},tasks:[{id:'t',course:'a',people:['me'],due:'2026-12-19',source:'培训中心',required:true}]},people:[],subjects:['技术'],depts:['培训中心'],tags:['云']}
test('catalog preserves learner visibility, task type and partial progress',()=>{
 assert.equal(progress(snapshot.state,sample),75)
 assert.equal(courseTask(snapshot.state,sample,true)?.id,'t')
 const base={query:'云',category:'',tag:'',dept:'',required:'必修',status:'进行中',sort:'最新发布'}
 assert.deepEqual(filterCourses(snapshot,base).map(course=>course.id),['a'])
 assert.deepEqual(filterCourses(snapshot,{...base,status:'已完成'}),[])
 assert.equal(canAccessRoute(snapshot,'course-detail'),true)
 assert.equal(canAccessRoute(snapshot,'learn'),true)
 assert.equal(canAccessRoute(snapshot,'editor'),false)
 assert.equal(legacyCourseLink('learn','a b','/c'),' /#/learn/a%20b/%2Fc'.trim())
})
test('scope and category counts use the server snapshot and deduplicate draft references',()=>{
 const admin=structuredClone(snapshot);admin.state.permissions=['course.edit'];admin.state.grants=[{scope:'department',permissions:['course.edit']}];admin.state.managedDepts=['培训中心'];admin.state.catalogKinds=['category','tag'];admin.state.edits={a:{...sample,category:'新分类'}}
 assert.equal(managedCourse(sample,admin),true);assert.equal(managedCourse({...sample,dept:'研发中心'},admin),false)
 assert.equal(canAccessRoute(admin,'catalog-settings'),true)
 assert.deepEqual(catalogCounts(admin.state,'category',['技术','新分类']),[{name:'技术',count:3},{name:'新分类',count:1}])
 assert.deepEqual(coverSources({...admin.state,renditions:{video:{kind:'video'}}},{...sample,cover:'asset',chapters:[{...sample.chapters[0],asset:'video',src:'assets/cloud.webm'}]}),['/api/media/asset','/assets/cloud.jpg','/api/stream/video/poster.jpg'])
})
test('resource filters preserve categories and conversion state',()=>{
 const file:ResourceItem={id:'v',filename:'课件.mp4',mime:'video/mp4',size:100,storage:'failed',direct:true,quickPreview:false,attachable:true,deletable:true,canRename:true,category:null,categoryName:'',ownerName:'',created:'',updated:'',courses:[]}
 assert.deepEqual(filterResources([file],{query:'课件',category:'none',type:'video',status:'failed'}),[file])
 assert.equal(resourceLabel(file),'原画可播放 · 清晰度生成失败')
})
