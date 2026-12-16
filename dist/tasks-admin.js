const taskPhases = [
 ['','全部状态'], ['open','进行中'], ['due','即将截止'], ['late','已逾期'],
 ['done','已完成'], ['ended','已结束'], ['withdrawn','已撤回']
];
const rosterTabs = [['done','已完成'],['started','进行中'],['new','未开始']];
const taskFilters = {query:'', course:'', phase:'', from:'', to:''};
let loadedTask = null, rosterTab = 'done', taskAdvanced = false;

function assignmentTitle(task) {
 return task.title || course(task.course)?.title || task.courseTitle || '课程已不可用';
}

function assignmentPhase(task, finished) {
 if(task.state==='ended'||task.state==='withdrawn')return task.state;
 if(task.people.length&&finished===task.people.length)return 'done';
 const left=days(task);
 return left<0?'late':left<=3?'due':'open';
}

function taskMatches(task, filters, phase, courseTitle) {
 const words=filters.query.trim().toLowerCase().split(/\s+/);
 const search=[task.title,courseTitle,task.source,task.onboardingPack?.title].filter(Boolean).join(' ').toLowerCase();
 return (!filters.phase||filters.phase===phase)
  &&(!filters.course||filters.course===task.course)
  &&(!filters.from||task.due>=filters.from)
  &&(!filters.to||task.due<=filters.to)
  &&words.every(word=>search.includes(word));
}

function phaseChip(phase) {
 const tone={late:'danger',due:'amber',done:'success',ended:'neutral',withdrawn:'neutral'};
 return chip(taskPhases.find(([key])=>key===phase)?.[1]||'进行中',tone[phase]||'');
}

function assignView() {
 const source=scopedTasks();
 const courses=[...new Map(source.map(task=>[task.course,course(task.course)?.title||task.courseTitle||'课程已不可用']))];
 const list=source.map(task=>{
  const finished=task.people.filter(person=>taskDone(task,person)).length;
  return {task,finished,phase:assignmentPhase(task,finished)};
 }).filter(({task,phase})=>taskMatches(task,taskFilters,phase,course(task.course)?.title||task.courseTitle))
 .sort((a,b)=>Number(taskOpen(b.task))-Number(taskOpen(a.task))||a.task.due.localeCompare(b.task.due));
 const page=sliceList('assignments',list);
 const rows=page.items.map(({task,finished,phase})=>{
  const selected=new Set(task.people);
  const departments=[...new Set(people.filter(p=>selected.has(p[0])).map(p=>p[2]).filter(Boolean))];
  const deptLabel=departments.length>2?departments.slice(0,2).join('、')+' 等':departments.join('、');
  const ratio=task.people.length?Math.round(100*finished/task.people.length):0;
  const title=assignmentTitle(task);
  const courseName=course(task.course)?.title||task.courseTitle;
  const rules=[task.required===false?'选修':'必修',task.quizRevision?'需通过测验':''].filter(Boolean).join(' · ');
  const taskLink=`<a class="assignment-name" href="${href('assign',task.id)}">${esc(title)}</a>${courseName&&title!==courseName?`<small>${esc(courseName)}</small>`:''}<small>${rules}</small>`;
  const audience=`<strong>${task.people.length} 人</strong>${deptLabel?`<small title="${esc(departments.join('、'))}">${esc(deptLabel)}</small>`:''}`;
  const movement=`<span class="deadline ${phase}">${esc(task.due)}</span>`;
  return `<tr role="row">
   ${listCell('',taskLink)}${listCell('指派对象',audience)}${listCell('截止日期',movement)}
   ${listCell('完成进度',bar(ratio)+`<small>${finished} / ${task.people.length} 人完成</small>`)}
   ${listCell('',phaseChip(phase))}
   ${listCell('',linkBtn('查看详情',href('assign',task.id)))}
  </tr>`;
 }).join('');
 const {query,phase,course:courseFilter,from,to}=taskFilters;
 const advancedTags=[
  ['course',courses.find(([id])=>id===courseFilter)?.[1]],
  ['date',from&&to?`截止 ${from} 至 ${to}`:'']
 ];
 const hasFilters=Boolean(query||phase||courseFilter||from||to);
 const advancedCount=Number(Boolean(courseFilter))+Number(Boolean(from&&to));
 const toolbar=`<form id="task-filters" class="panel filterbar task-filterbar" aria-label="任务筛选">
  ${uiSearch({cls:'task-search',name:'query',value:query,placeholder:'搜索任务或课程',label:'搜索任务或课程',autocomplete:'off'})}
  <select name="phase" aria-label="任务状态" data-active="${Boolean(phase)}">${taskPhases.map(([key,label])=>opt(key,phase,label)).join('')}</select>
  <button class="btn task-filter-toggle" type="button" data-act="task-toggle-filters"
   data-active="${advancedCount>0}" aria-expanded="${taskAdvanced}" aria-controls="task-advanced-filters">${ic('filter')}更多筛选${advancedCount?` (${advancedCount})`:''}</button>
  ${hasFilters?action('清除筛选','task-reset-filters'):''}
  <div id="task-advanced-filters" class="task-advanced-filters" ${taskAdvanced?'':'hidden'}>
   <select name="course" aria-label="任务课程" data-active="${Boolean(courseFilter)}">${opt('',courseFilter,'全部课程')}${courses.map(([key,title])=>opt(key,courseFilter,title)).join('')}</select>
   ${dateRangeControl('task-due-range',from,to,'截止日期范围')}
  </div>
 </form>${filterTags(advancedTags,'task-remove-filter')}`;
 return cardHead('任务管理','查看指派进度、管理截止日期和催办未完成人员。',`<div class="actions">
  ${connected?btn('入职包','onboarding-packs','book'):''}${source.length?btn('指派任务','assign-new','plus',true):''}
 </div>`)+
  (source.length?toolbar:'')+`<section class="panel pad assignment-list">${sectionHead(`已指派任务 <span class="count">${list.length}</span>`)}
   ${rows?table(['任务 / 课程','指派对象','截止日期','完成进度','状态','操作'],rows,'mobile-assignments')+page.footer:
     source.length?empty('没有符合当前筛选条件的任务。'):
       empty('创建学习任务后，这里会显示指派人员、截止日期和完成情况。',btn('指派学习任务','assign-new','plus',true))}
  </section>`;
}

function changeTaskFilters(values,focus,caret=null) {
 const form=document.querySelector('#task-filters');
 if(form)taskFilters.query=form.elements.query.value.trim();
 Object.assign(taskFilters,values);
 listPages.delete('assignments');
 render();
 const target=document.querySelector(focus);
 if(!target)return;
 if(caret!==null&&typeof target.setSelectionRange==='function'){
  target.focus({preventScroll:true});
  const pos=Math.min(caret,target.value.length);
  target.setSelectionRange(pos,pos);
 }else focusSelect(target);
}

function taskDetailView(id) {
 const task=scopedTasks().find(t=>t.id===id);
 if(!task)return empty('任务不存在或不在你的管理范围内。',linkBtn('返回任务管理',href('assign')));
 const title=assignmentTitle(task),courseName=course(task.course)?.title||task.courseTitle||'';
 return cardHead(title,title===courseName?'':courseName,linkBtn('任务管理',href('assign'),'back'))+
  `<div id="task-detail" aria-live="polite"><p class="footnote">正在读取任务详情…</p></div>`;
}

function mountTaskDetail(main,id) {
 const panel=main.querySelector('#task-detail');
 if(!panel)return;
 if(loadedTask?.id!==id){
  loadedTask=null;
  rosterTab='done';
  listPages.delete('task-roster');
 }
 const task=scopedTasks().find(t=>t.id===id);
 if(!connected){
  const c=course(task.course);
  loadedTask={...task,title:assignmentTitle(task),people:task.people.map(id=>{
   const person=people.find(p=>p[0]===id);
   return {id,name:person?.[1]||'已移除账号',dept:person?.[2]||'',available:Boolean(person),
    state:taskDone(task,id)?'done':learnt(c,id)?'started':'new',percent:progress(c,id)};
  })};
  renderTaskDetail(panel,loadedTask);
  return;
 }
 requestJson('/api/task-detail?'+new URLSearchParams({task:id})).then(data=>{
  if(!panel.isConnected)return;
  loadedTask=data;
  renderTaskDetail(panel,data);
 }).catch(error=>{
  if(panel.isConnected)panel.innerHTML=empty(esc(error.message),btn('重试','task-reload'));
 });
}

function renderTaskDetail(panel,task) {
 const done=task.people.filter(p=>p.state==='done').length, total=task.people.length;
 const pending=task.people.filter(p=>p.state!=='done'&&p.available);
 const mayRemind=taskOpen(task)&&pending.length&&(task.late||days(task)>=0);
 const phase=assignmentPhase(task,done);
 const mayEdit=connected&&taskOpen(task);
 const attrs=`data-id="${esc(task.id)}"`;
 const tabCounts=Object.fromEntries(rosterTabs.map(([key])=>[key,task.people.filter(p=>p.state===key).length]));
 if(!tabCounts[rosterTab]&&!panel.querySelector('.task-roster-tabs')){
  rosterTab=rosterTabs.find(([key])=>tabCounts[key])?.[0]||'done';
 }
 const page=sliceList('task-roster',task.people.filter(person=>person.state===rosterTab),12,'人');
 const rows=page.items.map(person=>`<tr role="row">
  ${listCell('',`<strong>${esc(person.name)}</strong>`)}
  ${listCell('部门',esc(person.dept||'—'))}
  ${listCell('学习进度',bar(person.percent)+(person.state==='started'&&person.percent===100?`<small>${task.quizRevision?'未达到测验或截止日期要求':'未达到任务期限要求'}</small>`:''))}
  ${listCell('',person.available?chip('可学习','success'):chip('当前不可学习','neutral'))}
 </tr>`).join('');
 const last=task.remindedAt?new Date(task.remindedAt).toLocaleString('zh-CN',{
  timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false
 }):task.reminded;
 panel.innerHTML=`<section class="panel pad task-summary">
   <div class="task-summary-head">
    <div><div class="actions"><h2>任务概况</h2>${phaseChip(phase)}</div>
     <p class="footnote">${task.required===false?'选修':'必修'} · ${task.quizRevision?'需通过测验 · ':''}${esc(task.source)} 指派 · ${esc(task.due)} 截止 · ${task.late?'允许逾期完成':'逾期完成不计入任务'}</p>
     ${task.onboardingPack?`<p class="footnote">来自入职包 · ${esc(task.onboardingPack.title)}</p>`:''}
     ${last?`<p class="footnote">上次催办 ${esc(last)}</p>`:''}
     ${!taskOpen(task)?'<p class="footnote">以下为任务关闭时保留的进度。</p>':''}
    </div>
    <div class="actions task-detail-actions">
     ${mayRemind?btn('催办未完成人员','remind','bell',true,attrs):''}
     ${mayRemind?btn('复制催办文案','task-copy','copy'):''}
     ${connected&&done<total?linkBtn('导出未完成名单','/api/task-pending.xlsx?'+new URLSearchParams({task:task.id}),'download'):''}
     ${mayEdit?rowActions(task.title,btn('调整截止日期','task-reschedule','edit')+
       btn('结束任务','task-end','check')+btn('撤回任务','task-withdraw','x',false,'data-danger')):''}
    </div>
   </div>
   <div class="task-overall-progress"><strong>${done} / ${total} 人已完成</strong>${bar(total?Math.round(100*done/total):0)}</div>
  </section>
  <section class="panel pad task-roster">
   <div class="tabbar task-roster-tabs" aria-label="学习状态">${rosterTabs.map(([key,label])=>
    `<button type="button" class="tab ${key===rosterTab?'sel':''}" data-act="task-roster-tab" data-val="${key}" aria-pressed="${key===rosterTab}">${label} (${tabCounts[key]})</button>`
   ).join('')}</div>
   ${rows?table(['姓名','部门','学习进度','课程可用性'],rows,'mobile-task-roster')+page.footer:empty('当前分组暂无学员。')}
  </section>`;
}

function changeTask(operation) {
 const task=loadedTask;
 if(!connected||!task||current()[0]!=='assign'||task.id!==current()[1]||!taskOpen(task))return;
 const reschedule=operation==='reschedule';
 const title={reschedule:'调整截止日期',end:'结束任务',withdraw:'撤回任务'}[operation];
 const effects={end:'学员的任务进度将以结束时的结果为准，待发提醒会被取消。',
  withdraw:'任务会从学员的学习任务和任务报表中移除，之前的课程学习记录将保留。'};
 modal(title,`<form id="task-action-form" data-dirty>
   ${reschedule?`<label class="field">新的截止日期<input name="due" type="date" min="${day()}" value="${esc(task.due>=day()?task.due:day())}" required></label>`:
    confirmationImpact(task.title,effects[operation])}
   <p class="error" role="alert"></p>
   <div class="actions">${btn('取消','close')}<button class="btn primary" type="submit">确认${title}</button></div>
  </form>`);
 const form=dlg.querySelector('#task-action-form');
 form.onsubmit=async event=>{
  event.preventDefault();event.stopPropagation();
  const submit=form.querySelector('[type=submit]');
  if(submit.disabled)return;
  submit.disabled=true;
  try{
   const due=new FormData(form).get('due');
   await post('task-change',{id:task.id,revision:task.revision,operation,due,confirm:true});
   closeModal();
   await updateServerView();
   toast(reschedule?'截止日期已更新':operation==='end'?'任务已结束':'任务已撤回');
  }catch(error){if(form.isConnected)form.querySelector('[role=alert]').textContent=error.message;else toast(error.message)}
  finally{submit.disabled=false}
 };
}

async function copyTaskReminder() {
 const task=loadedTask;
 if(!task||task.id!==current()[1])return;
 const people=task.people.filter(p=>p.available&&p.state!=='done');
 if(!people.length)return;
 const names=people.map(p=>p.name).join('、');
 const recipients=names.length<=800?names:`${people.length} 位尚未完成该任务的同事`;
 const text=`【学习任务提醒】请${recipients}${days(task)<0?'尽快完成已逾期的':'在 '+task.due+' 前完成'}「${task.title}」。请登录知序学堂，在「学习任务」中查看。`;
 try{
  await navigator.clipboard.writeText(text);
  toast('催办文案已复制');
 }catch{
  modal('复制催办文案',`<label class="field">选中以下文案，复制后粘贴到群聊<textarea rows="5" readonly>${esc(text)}</textarea></label>`);
  const area=dlg.querySelector('textarea');
  area.focus();area.select();
 }
}
