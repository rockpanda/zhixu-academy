import type {QuizQuestion,QuizView} from '../api/types.ts'
export function blankQuestion():QuizQuestion{return {type:'single',prompt:'',options:['','','',''],answers:[]}}
export function normalizeQuestion(question:QuizQuestion):QuizQuestion{
  if(question.type==='boolean')return {...question,prompt:question.prompt.trim(),options:['正确','错误'],answers:(question.answers||[]).filter(index=>index===0||index===1)}
  const options:string[]=[],answers:number[]=[]
  question.options.forEach((option,index)=>{const value=option.trim();if(value){if(question.answers?.includes(index))answers.push(options.length);options.push(value)}})
  return {type:question.type,prompt:question.prompt.trim(),options,answers}
}
export function validateQuiz(quiz:QuizView):string{
  if(!Number.isInteger(quiz.passing)||quiz.passing!<1||quiz.passing!>100||!Number.isInteger(quiz.maxAttempts)||quiz.maxAttempts!<1||quiz.maxAttempts!>50)return '请填写有效及格线和次数。'
  const questions=quiz.questions||[]
  if(questions.length>50||quiz.enabled&&!questions.length)return '请设置 1–50 道题。'
  for(const [index,raw] of questions.entries()){
    const q=normalizeQuestion(raw),n=q.answers?.length||0
    if(!q.prompt||q.options.length<2||q.options.length>8||q.options.some(option=>option.length>150)||q.prompt.length>500||(q.type==='multiple'?n<2:n!==1))return `第 ${index+1} 题题干、选项或正确答案不完整。`
  }
  return ''
}
