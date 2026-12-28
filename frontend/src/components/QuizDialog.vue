<script setup lang="ts">
import {computed,ref,onMounted,onBeforeUnmount} from 'vue'
import {academyApi,ApiError} from '../api/client'
import type {QuizView,QuizQuestion} from '../api/types'
import {blankQuestion,normalizeQuestion,validateQuiz} from '../domain/quiz'
import {newId} from '../domain/editor'
import {useSessionStore} from '../stores/session'
import UiDialog from './UiDialog.vue'
import UiDialogFooter from './UiDialogFooter.vue'
import UiButton from './UiButton.vue'
import UiField from './UiField.vue'
import UiSelect from './UiSelect.vue'
import UiCheck from './UiCheck.vue'
import UiBanner from './UiBanner.vue'
import EmptyState from './EmptyState.vue'
const props=defineProps<{course:string;edit?:boolean}>(),emit=defineEmits<{close:[]}>()
const session=useSessionStore(),quiz=ref<QuizView|null>(null),answers=ref<number[][]>([]),loading=ref(true),busy=ref(false),error=ref(''),success=ref(''),attempt=ref(newId()),frozen=ref<number[][]|null>(null)
const controller=new AbortController()
const eligible=computed(()=>Boolean(quiz.value?.enabled&&quiz.value.eligible&&!quiz.value.history?.some(item=>item.passed)&&(quiz.value.history?.length||0)<(quiz.value.maxAttempts||0)))
const unavailable=computed(()=>quiz.value?.history?.some(item=>item.passed)?'已通过测验。':(quiz.value?.history?.length||0)>=(quiz.value?.maxAttempts||0)?'提交次数已用完。':'请先完成课程全部章节。')
async function load(){loading.value=true;error.value='';try{const data=await academyApi.quiz(props.course,Boolean(props.edit),controller.signal);if(controller.signal.aborted)return;quiz.value={...data,passing:data.passing??60,maxAttempts:data.maxAttempts??3,questions:data.questions||[]};answers.value=(data.questions||[]).map(()=>[]);frozen.value=null;attempt.value=newId()}catch(reason){if(!controller.signal.aborted)error.value=(reason as Error).message}finally{loading.value=false}}
onMounted(load);onBeforeUnmount(()=>controller.abort())
function setType(question:QuizQuestion,type:QuizQuestion['type']){question.type=type;question.answers=[];if(type==='boolean')question.options=['正确','错误'];else if(question.options.length<4)question.options=[...question.options,...Array(4-question.options.length).fill('')]}
function correct(question:QuizQuestion,index:number,on:boolean){question.answers=on?question.type==='multiple'?[...new Set([...(question.answers||[]),index])]:[index]:(question.answers||[]).filter(value=>value!==index)}
function removeOption(question:QuizQuestion,index:number){question.options.splice(index,1);question.answers=(question.answers||[]).filter(value=>value!==index).map(value=>value>index?value-1:value)}
function answer(index:number,option:number,on:boolean,multiple:boolean){if(frozen.value)return;answers.value[index]=on?multiple?[...new Set([...answers.value[index],option])]:[option]:answers.value[index].filter(value=>value!==option)}
async function submit(){if(!quiz.value||busy.value)return;error.value='';success.value='';if(props.edit){error.value=validateQuiz(quiz.value);if(error.value)return;busy.value=true;try{await academyApi.saveQuiz(props.course,{enabled:quiz.value.enabled,revision:quiz.value.revision||0,passing:quiz.value.passing,maxAttempts:quiz.value.maxAttempts,issueCertificate:quiz.value.issueCertificate===true,questions:quiz.value.questions?.map(normalizeQuestion)||[]});await Promise.all([load(),session.load()]);success.value='测验配置已保存。'}catch(reason){error.value=(reason as Error).message}finally{busy.value=false};return}
 if(!eligible.value&&!frozen.value)return
 if(!frozen.value){if(answers.value.some(value=>!value.length)){error.value='请填写所有题目。';return}frozen.value=answers.value.map(value=>[...value].sort((a,b)=>a-b))}
 busy.value=true
 try{const result=await academyApi.takeQuiz({course:props.course,revision:quiz.value.revision!,attempt:attempt.value,answers:frozen.value});success.value=`得分 ${result.score}，${result.passed?'已通过测验。':'未通过测验。'}`;const message=success.value;await load();success.value=message;await session.load()}
 catch(reason){error.value=(reason as Error).message;if(reason instanceof ApiError&&reason.status>=400&&reason.status<500){frozen.value=null;attempt.value=newId()}else error.value+='。可重试提交同一份答卷。'}finally{busy.value=false}
}
</script>
<template><UiDialog :title="edit?'配置课程测验':'课程测验'" :busy="busy" @close="emit('close')"><p v-if="loading" class="footnote" role="status">正在加载…</p><UiBanner v-if="error" tone="danger">{{error}}</UiBanner><UiBanner v-if="success">{{success}}</UiBanner><template v-if="quiz&&!loading"><form v-if="edit" @submit.prevent="submit"><UiCheck label="启用测验" :model-value="quiz.enabled" @update:model-value="quiz.enabled=$event"/><UiCheck label="通过测验后颁发结业证书" :model-value="!!quiz.issueCertificate" @update:model-value="quiz.issueCertificate=$event"/><p class="footnote">启用后，新通过测验的学员将获得证书，每人每门课程最多一张。</p><div class="formgrid"><UiField label="及格分"><input v-model.number="quiz.passing" type="number" min="1" max="100" required/></UiField><UiField label="最大提交次数"><input v-model.number="quiz.maxAttempts" type="number" min="1" max="50" required/></UiField></div>
<div id="quiz-questions">
<section v-for="(question,index) in quiz.questions" :key="index" class="quiz-question"><div class="quiz-question-head"><h3>第 {{index+1}} 题</h3><button type="button" class="linkbtn" @click="quiz.questions?.splice(index,1)">移除此题</button></div><UiField label="题型"><UiSelect :model-value="question.type" aria-label="题型" :options="[{value:'single',label:'单选'},{value:'multiple',label:'多选'},{value:'boolean',label:'判断'}]" @update:model-value="setType(question,$event as QuizQuestion['type'])"/></UiField><UiField label="题干"><input v-model="question.prompt" maxlength="500" required/></UiField><p class="footnote">勾选正确答案。</p>
<div v-for="(option,n) in question.options" :key="n" class="quiz-option">
  <label class="quiz-correct">
    <input type="checkbox" data-answer :aria-label="`选项 ${n+1} 为正确答案`"
      :checked="!!question.answers?.includes(n)"
      @change="correct(question,n,($event.target as HTMLInputElement).checked)" />
  </label>
  <label v-if="question.type!=='boolean'" class="field">
    <input v-model="question.options[n]" maxlength="150" :aria-label="`选项 ${n+1}`" :placeholder="`选项 ${n+1}`" />
  </label>
  <span v-else>{{option}}</span>
  <button v-if="question.type!=='boolean'&&question.options.length>2" type="button" class="linkbtn"
    :aria-label="`移除选项 ${n+1}`" @click="removeOption(question,n)">移除</button>
</div>
<UiButton v-if="question.type!=='boolean'&&question.options.length<8" @click="question.options.push('')">添加选项</UiButton></section>
</div>
<UiButton :disabled="(quiz.questions?.length||0)>=50" icon="plus" @click="quiz.questions?.push(blankQuestion())">添加题目</UiButton><UiDialogFooter label="保存测验" :busy="busy" @cancel="emit('close')"/></form><EmptyState v-else-if="!quiz.enabled" message="当前课程暂无测验。"/><template v-else><p class="meta">及格分 {{quiz.passing}} · 已提交 {{quiz.history?.length||0}} / {{quiz.maxAttempts}} 次</p><UiBanner v-if="quiz.earnedCertificate">已获得结业证书，可在我的学习中查看。</UiBanner><UiBanner v-else-if="quiz.issueCertificate">完成课程并通过测验后可获得结业证书。</UiBanner><div v-if="quiz.history?.length" class="tablewrap"><table><thead><tr><th>日期</th><th>成绩</th><th>结果</th></tr></thead><tbody><tr v-for="(item,index) in quiz.history" :key="index"><td>{{item.created}}</td><td>{{item.score}}</td><td>{{item.passed?'已通过':'未通过'}}</td></tr></tbody></table></div><form v-if="eligible||frozen" @submit.prevent="submit"><fieldset v-for="(question,index) in quiz.questions" :key="index" class="permission-options quiz-answer" :disabled="busy||!!frozen"><legend>{{index+1}}. {{question.prompt}}</legend><label v-for="(option,n) in question.options" :key="n" class="check"><input :type="question.type==='multiple'?'checkbox':'radio'" :name="`question-${index}`" :checked="answers[index]?.includes(n)" @change="answer(index,n,($event.target as HTMLInputElement).checked,question.type==='multiple')"/>{{option}}</label></fieldset><UiDialogFooter :label="frozen?'重试提交':'提交答卷'" :busy="busy" @cancel="emit('close')"/></form><p v-else class="footnote">{{unavailable}}</p></template></template><UiButton v-else-if="error&&!loading" @click="load">重试加载</UiButton></UiDialog></template>
