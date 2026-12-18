
 const moDate=d=>`${Number(d.slice(5,7))} 月 ${Number(d.slice(8,10))} 日`;
 function courseVideoLength(c) {
  const seconds=c.chapters.filter(ch=>ch.kind==='video').reduce((sum,ch)=>sum+(ch.duration||0),0);
  if(!seconds)return '';
  return seconds<60?`${Math.round(seconds)} 秒`:`${Math.round(seconds/60)} 分钟`;
 }
 function courseCardContent(c,context,showLength=false,showFeatured=false) {
  const length=showLength?courseVideoLength(c):'';
  const featured=showFeatured&&c.featured?'<span class="cover-featured">精选</span>':'';
  return `<div class="cover">${courseArt(c)}${featured}${length?`<span class="cover-duration">${length}</span>`:''}</div>
   <div class="coursebody"><div class="tinyrow"><span>${esc(c.category)}</span><span>·</span><span>${esc(context)}</span></div>
    <h3 class="cardname">${esc(c.title)}</h3>
    <div class="coursebottom"><span class="withicon">${ic('user')}${esc(c.author||'讲师未填写')}</span>
     <span class="withicon">${ic('layers')}${c.chapters.length} 个章节</span></div>
   </div>`;
 }
 function courseCard(c, {showLength=false, showProgress=false} = {}) {
  const pct=showProgress?progress(c):null;
  const footer=showProgress?`<div class="learning-card-progress" data-complete="${pct===100}">
    <div><span>学习进度</span><strong>${pct}%</strong></div>
    <progress max="100" value="${pct}" aria-label="学习进度"></progress>
   </div>`:'';
  return `<a class="course course-tile${showProgress?' learning-course-tile':''}" href="${courseLink(c)}">${courseCardContent(c,myTask(c)?'必修':'选修',showLength,true)}${footer}</a>`;
 }
 function hasLearningActivity(c) {
  return c.chapters.some(ch=>{
   const record=mark(c.id,ch.id);
   return record.seconds>0||record.position>0||record.page>0||fraction(c,ch,record)>0;
  });
 }
 function resumeCard(c){
  const ch=firstCh(c), record=mark(c.id,ch.id);
  const position=ch.kind==='video'&&record.position>0?`上次看到 ${time(record.position)}`:
   ch.kind==='slides'&&Number.isInteger(record.page)?`上次读到第 ${Math.min(record.page+1,ch.slides.length)} 页`:'';
  const chapter=`第 ${c.chapters.indexOf(ch)+1} 节 · ${ch.title}`;
  return `<a class="resume" href="${learnLink(c)}"><span class="resume-art">${courseArt(c)}</span>
   <div class="grow"><h3 title="${esc(c.title)}">${esc(c.title)}</h3><small class="meta resume-chapter" title="${esc(chapter)}">${esc(chapter)}</small>
    ${position?`<small class="resume-position">${esc(position)}</small>`:''}
   </div><div class="resume-footer">${bar(progress(c))}<span class="resume-play">${ic('play')}继续</span></div></a>`;
 }
 function taskRow(t){const c=course(t.course);return `<a class="taskrow" href="${courseLink(c)}"><span class="taskicon ${days(t)<=2?'urgent':''}">${ic('clip')}</span><span class="grow"><b>${esc(c.title)}</b><small class="${days(t)<=2?'urgenttxt':''}">${moDate(t.due)}截止 · ${remaining(t)}</small></span>${ic('chevr')}</a>`}
 function featuredCourses(all=S.courses.filter(visible)) {
  const chosen=all.filter(c=>c.featured===true);
  return S.featuredConfigured||chosen.length?chosen:['cloud','ai','team'].map(course).filter(visible);
 }
 function featuredDescription(c) {
  const intro=c.intro?.trim();
  const normalized=text=>text.normalize('NFKC').toLowerCase().replace(/[\p{P}\s]/gu,'');
  const title=normalized(c.title);
  const chapters=[...new Set(c.chapters.map(ch=>ch.title.trim()).filter(name=>name&&normalized(name)!==title))].slice(0,2);
  const detail=intro&&normalized(intro)!==title?intro:chapters.length?'课程内容包括'+chapters.join('、')+'。':'';
  const learners=S.courseStats?.[c.id]?.started;
  const metadata=[c.author&&c.author+' 主讲',c.chapters.length+' 个章节',courseVideoLength(c),learners>0?`${learners} 人已学习`:''].filter(Boolean);
  return `<span class="hero-tag">${ic('spark')}本期精选</span>
   <h2>${esc(c.title)}</h2>
   <p class="hero-desc">${detail?esc(detail):''}</p>
   <div class="hero-meta">${metadata.map(value=>`<span>${esc(value)}</span>`).join('')}</div>
   <a class="btn primary" href="${courseLink(c)}">${ic('book')}查看课程</a>`;
 }

 function homeFeatured(featured,hasCourses) {
  if(!featured.length)return empty(hasCourses?'暂未设置精选课程':'暂无可见课程',linkBtn('浏览课程',href('courses')));
  const index=transient.hero%featured.length,c=featured[index];
  return `<section class="hero" aria-label="本期精选">
   <div class="hero-art" aria-hidden="true">${courseArt(c)}</div>
   <div class="hero-content">${featuredDescription(c)}</div>
   ${featured.length>1?`<div class="hero-pager" role="group" aria-label="切换精选课程">
    <button type="button" class="hero-arrow" data-hero-step="-1" aria-label="上一门精选课程">${ic('left')}</button>
    ${featured.map((item,i)=>`<button type="button" class="hero-dot ${i===index?'sel':''}" data-hero-index="${i}"
     aria-current="${i===index}" aria-label="精选课程 ${i+1}，${esc(item.title)}"><i></i></button>`).join('')}
    <button type="button" class="hero-arrow" data-hero-step="1" aria-label="下一门精选课程">${ic('chevr')}</button>
   </div>`:''}</section>`;
 }

 function mountHomeHero() {
  const hero=document.querySelector('.overview .hero');
  const featured=featuredCourses();
  if (!hero||featured.length<2) return;
  transient.hero%=featured.length;
  const cover=hero.querySelector('.hero-art');
  const content=hero.querySelector('.hero-content');
  const dots=[...hero.querySelectorAll('.hero-dot')];
  const motion=window.matchMedia('(prefers-reduced-motion: reduce)');
  const show=index=>{
   transient.hero=(index+featured.length)%featured.length;
   const current=featured[transient.hero];
   cover.innerHTML=courseArt(current);
   content.innerHTML=featuredDescription(current);
   refreshArt();
   refreshCourseCovers();
   dots.forEach((dot,i)=>{
    const selected=i===transient.hero;
    dot.classList.toggle('sel',selected);
    dot.setAttribute('aria-current',String(selected));
   });
  };
  hero.addEventListener('click',event=>{
   const arrow=event.target.closest('[data-hero-step]');
   const dot=event.target.closest('[data-hero-index]');
   if(arrow)show(transient.hero+Number(arrow.dataset.heroStep));
   if(dot)show(Number(dot.dataset.heroIndex));
  });
  const timer=setInterval(()=>{
   if (document.hidden||motion.matches||hero.matches(':hover')||hero.contains(document.activeElement)||dlg.open) return;
   show(transient.hero+1);
  },6000);
  cleanup=()=>clearInterval(timer);
 }
 function managementView() {
  const managed=canEdit()?S.courses.filter(scope):[];
  const pending=canPublish()?managed.filter(c=>(S.edits[c.id]||c).status==='待审核'):[];
  const tasks=canAssign()?scopedTasks():[];
  const due=tasks.filter(t=>taskOpen(t)&&days(t)<0&&t.people.some(person=>!taskDone(t,person)));
  const groups=[
   ['教学',[
    ['editor','课程管理','ppt',canEdit()],
    ['assign','任务管理','assign',canAssign()],
    ['reports','学习报表','chart',canReport()],
    ['resources','资源库','folder',platformEnabled()&&canEdit()]
   ]],
   ['组织',[
    ['departments','部门管理','people',canManageDepartments()],
    ['users','用户管理','user',canManageUsers()],
    ['roles','角色权限','shield',canManageUsers()]
   ]],
   ['系统',[
    ['operations','运营管理','notice',canOperate()],
    ['site-settings','全站设置','settings',canManageUsers()&&isSuperAdmin()],
    ['dingtalk','钉钉设置','people',isSuperAdmin()],
    ['audit','操作日志','clock',isSuperAdmin()]
   ]]
  ].map(([title,items])=>[title,items.filter(([, , , allowed])=>allowed)]).filter(([,items])=>items.length);
  const report=canReport()?reportData({}):null;
  const required=report?.metricPairs||[];
  const completed=required.filter(pair=>pair.done).length;
  const [studyTime,unit]=report?reportDuration(report.items):[];
  const stats=report?[
   ['必修完成率',percent(completed,required.length),'chart','reports',required.length?`已完成 ${completed} / ${required.length} 人次`:'暂无必修指派'],
   ['学习人数',new Set(report.items.filter(i=>i.started).map(i=>i.p[0])).size,'people','reports','有学习记录的学员'],
   ['课程完成人次',report.items.filter(i=>i.pct===100).length,'book','reports','按学员与课程计数'],
   ['累计学习时长',studyTime,'clock','reports',unit],
  ]:[
   ...(canEdit()?[['已发布课程',managed.filter(c=>c.status==='已发布').length,'book','editor','门']]:[]),
   ...(canAssign()?[['已指派任务',tasks.length,'assign','assign','项']]:[])
  ];
  const departments=report?[...new Set(report.ps.map(p=>p[2]))].map(dept=>{
   const assigned=required.filter(t=>t.p[2]===dept),completed=assigned.filter(t=>t.done).length;
   return {dept,assigned:assigned.length,completed,rate:assigned.length?Math.round(100*completed/assigned.length):null};
  }).filter(row=>row.assigned).sort((a,b)=>a.rate-b.rate||b.assigned-a.assigned):[];
  const metrics=stats.length?`<section class="overview-stats" aria-label="培训统计">${stats.map(([label,value,icon,route,detail],index)=>
   `<a class="panel overview-stat${index?'':' is-lead'}" href="${href(route)}"><span>${ic(icon)}${label}</span><strong>${esc(value)}</strong><small>${esc(detail)}</small></a>`).join('')}</section>`:'';
  const overdueRows=due.sort((a,b)=>a.due.localeCompare(b.due)).map(t=>{
   const left=t.people.filter(id=>!taskDone(t,id)).length;
   return `<a class="overview-item" href="${href('assign',t.id)}"><span class="queue-tag late">已逾期</span><span><b>${esc(assignmentTitle(t))}</b><small>${esc(t.due)} 截止 · ${left} 人未完成</small></span>${ic('chevr')}</a>`;
  });
  const reviewRows=pending.map(c=>
   `<a class="overview-item" href="${href('editor',c.id,'detail')}"><span class="queue-tag">待审核</span><span><b>${esc((S.edits[c.id]||c).title)}</b><small>${esc(c.dept)}</small></span>${ic('chevr')}</a>`);
  const extra=[...overdueRows.slice(3),...reviewRows.slice(3)];
  const inbox=canPublish()||canAssign()?`<section class="panel pad overview-inbox">
   ${sectionHead('待处理事项',`<span class="count">${due.length+pending.length}</span>`)}
   ${[...overdueRows.slice(0,3),...reviewRows.slice(0,3)].join('')||'<p class="overview-empty">暂无逾期任务或待审核课程。</p>'}
   ${extra.length?uiDisclosure(`查看其余 ${extra.length} 项待办`,extra.join(''),{cls:'overview-more'}):''}
  </section>`:'';
  const ranking=report?`<section class="panel pad overview-ranking">
   ${sectionHead('部门必修完成率',`<a class="linkbtn" href="${href('reports')}">学习报表 ${ic('chevr')}</a>`)}
   ${departments.slice(0,5).map(row=>`<div class="dept-result"><span>${esc(row.dept)}</span><small>${row.completed} / ${row.assigned} 人次</small><b>${row.rate}%</b><span class="track"><i style="width:${row.rate}%"></i></span></div>`).join('')||'<p class="overview-empty">指派必修任务后，这里会显示各部门的完成情况。</p>'}</section>`:'';
  const links=groups.length?`<section class="panel pad overview-shortcuts">${sectionHead('管理入口')}
   <div class="overview-groups">${groups.map(([title,items])=>`<div><h3>${title}</h3>${items.map(([route,label,icon])=>
    `<a href="${href(route)}">${ic(icon)}<span>${label}</span>${route==='users'&&S.accounts?`<small>${S.accounts.filter(u=>u.status==='active').length} 个启用账号</small>`:route==='editor'?`<small>${managed.filter(c=>c.status==='已发布').length} 门已发布</small>`:''}</a>`).join('')}</div>`).join('')}</div></section>`:'';
  const actions=`<div class="actions">${canAssign()?btn('指派任务','assign-new','plus',true):''}${linkBtn('进入学习空间',href('home'),'book')}</div>`;
  return cardHead('管理概览',`${myDept} · ${roleLabel()}`,actions)+`<div class="admin-overview">${metrics}
   ${inbox||ranking?`<div class="overview-work">${inbox}${ranking}</div>`:''}${links}</div>`;
 }
 function homeStudyParts(){
  const seconds=S.courses.filter(visible).reduce((n,c)=>n+duration(c),0);
  if(seconds<60)return ['0','分钟'];
  if(seconds<3600)return [String(Math.round(seconds/60)),'分钟'];
  return [String(Math.round(seconds/360)/10),'小时'];
 }
 function homePlain(text){
  return String(text||'').replace(/\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi,'').replace(/\s+/g,' ').trim();
 }
 function homeDateLabel(value){
  const match=String(value||'').match(/(\d{4})-(\d{2})-(\d{2})/);
  return match?`${match[2]}-${match[3]}`:homePlain(value);
 }
 function homeNews(){
  const posts=(S.announcements||[]).filter(item=>item.published!==false)
   .sort((a,b)=>Number(!!b.pinned)-Number(!!a.pinned)||String(b.updated||'').localeCompare(String(a.updated||'')));
  const item=(tag,attrs,title,date,excerpt)=>{
   const body=excerpt&&excerpt!==title?`<span class="home-news-excerpt">${esc(excerpt)}</span>`:'';
   return `<${tag} class="home-news-item" ${attrs}><span class="home-news-copy"><b>${esc(title)}</b>${body}</span><small>${esc(date)}</small></${tag}>`;
  };
  if(posts.length)return posts.slice(0,3).map(post=>{
   const title=homePlain(post.title)||'公告';
   return item('button',`type="button" data-act="bulletin-view" data-id="${esc(post.id)}"`,title,homeDateLabel(post.updated),homePlain(post.content));
  }).join('');
  return (S.notices||[]).slice(0,3).map(post=>{
   const title=homePlain(post.title)||'通知';
   return item('a',`href="#/notifications"`,title,homeDateLabel(post.date),'');
  }).join('');
 }
 function homeView(){
  const all=S.courses.filter(visible),featured=featuredCourses(all);
  const tasks=mine().filter(t=>taskOpen(t)&&!taskDone(t));
  const percentages=new Map(all.map(c=>[c.id,progress(c)]));
  const started=new Set(all.filter(hasLearningActivity).map(c=>c.id));
  const inProgress=all.filter(c=>started.has(c.id)&&percentages.get(c.id)<100)
   .sort((a,b)=>(S.touch[b.id]||0)-(S.touch[a.id]||0));
  const completed=all.filter(c=>percentages.get(c.id)===100).length;
  const interests=new Set(all.filter(c=>S.fav.includes(c.id)||started.has(c.id)).map(c=>c.category));
  const featuredIds=new Set(featured.map(c=>c.id));
  const candidates=all.filter(c=>transient.rec==='全部'||c.category===transient.rec)
   .sort((a,b)=>Number(interests.has(b.category))-Number(interests.has(a.category))||b.date.localeCompare(a.date));
  const pinned=candidates.filter(c=>c.recommendationPinned);
  const unpinned=candidates.filter(c=>!c.recommendationPinned);
  const fresh=unpinned.filter(c=>!featuredIds.has(c.id)&&!started.has(c.id));
  const rec=[...pinned,...(fresh.length?fresh:unpinned.filter(c=>featuredIds.has(c.id)))].slice(0,3);
  const date=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'long',day:'numeric',weekday:'long'}).format(new Date());
  const glance=[['待办',String(tasks.length),'','#/tasks','task'],['累计学习',...homeStudyParts(),'','clock'],['已完成',String(completed),'门','#/my-learning','check']];
  const news=homeNews();
  return cardHead('欢迎回来，'+displayName,completed?`你已完成 ${completed} 门课程。`:'',`<span class="date home-date">${ic('cal')}${date}</span>`)+`
   <div class="overview home-overview">${homeFeatured(featured,all.length>0)}
    <section class="panel home-glance" aria-label="学习概览">
     ${sectionHead('学习概览')}
     <div class="home-glance-stats">${glance.map(([name,num,unit,href,icon])=>`${href?`<a class="home-glance-stat" href="${href}">`:`<span class="home-glance-stat">`}<span class="home-glance-label">${ic(icon)}<small>${esc(name)}</small></span><span class="home-glance-value"><b>${esc(num)}</b><em>${esc(unit)}</em></span>${href?'</a>':'</span>'}`).join('')}</div>
    </section>
    <section class="panel home-board">
     ${sectionHead('通知公告',`<a class="linkbtn" href="#/notifications">通知中心${ic('chevr')}</a>`)}
     <div class="home-board-list">${news||`<p class="home-board-empty"><span class="home-board-mark">${ic('notice')}</span>暂无公告。</p>`}</div>
    </section>
   </div>
   <section class="section resume-section">${sectionHead(`继续学习 ${inProgress.length?`<span class="count">${inProgress.length}</span>`:''}`,
    `<a class="linkbtn" href="#/my-learning">我的学习${ic('chevr')}</a>`)}
    ${inProgress.length?`<div class="resumelist">${inProgress.slice(0,4).map(resumeCard).join('')}</div>`:empty('还没有进行中的课程。')}
   </section>
   <section class="section">
    ${sectionHead('推荐课程',`<div class="sectabs">${['全部',...subjects].map(s=>`<button class="pill ${s===transient.rec?'sel':''}" data-act="rec" data-val="${esc(s)}" aria-pressed="${s===transient.rec}">${esc(s)}</button>`).join('')}</div>`)}
    ${rec.length?`<div class="coursegrid recommend-grid">${rec.map(c=>courseCard(c,{showLength:true})).join('')}</div>`:empty(transient.rec==='全部'?'暂无其他推荐课程。':'该分类暂无推荐课程。')}
   </section>
  `
 }
 function catalogView(){const all=S.courses.filter(visible),f=transient;
 const db=all.filter(c=>(!f.q||[c.title,c.author,c.category,...c.tags||[]].some(v=>v.toLowerCase().includes(f.q.toLowerCase())))&&(!f.cat||c.category===f.cat)&&(!f.tag||c.tags?.includes(f.tag))&&(!f.dept||c.dept===f.dept)&&(!f.required||(myTask(c)?'必修':'选修')===f.required)&&(!f.st||f.st===(progress(c)===100?'已完成':hasLearningActivity(c)?'进行中':'未开始')));
 const popularity=c=>S.courseStats?.[c.id]?.started??people.filter(p=>learnt(c,p[0])).length,rate=c=>(S.courseStats?.[c.id]?.finished??people.filter(p=>progress(c,p[0])===100).length)/Math.max(1,popularity(c));
 db.sort((a,b)=>f.sort==='最热学习'?popularity(b)-popularity(a):f.sort==='完成率'?rate(b)-rate(a):b.date.localeCompare(a.date));
 const select=(key,label,options)=>`<label class="catalog-filter-field"><span>${label}</span>
  <select data-filter="${key}" data-active="${Boolean(f[key])}">${opt('',f[key],'全部')}${options.map(value=>opt(value,f[key])).join('')}</select>
 </label>`;
 const advanced=[['tag',f.tag],['required',f.required],['st',f.st],['dept',f.dept]];
 const filterCount=advanced.filter(([,label])=>label).length;
 const filters=filterTags([['q',f.q],...advanced],'clear-catalog-filter');
 const categoryTabs=[['','全部'],...subjects.map(subject=>[subject,subject])].map(([value,label])=>
  `<button type="button" class="pill ${f.cat===value?'sel':''}" data-act="catalog-category" data-val="${esc(value)}"
    aria-pressed="${f.cat===value}">${esc(label)}</button>`).join('');
 return cardHead('课程中心','浏览公司课程，按岗位需要选择视频和课件。')+`<div class="sec-title catalog-list-head">
 <h2>全部课程 <span class="count">${db.length}</span></h2>
 <form id="catalog-form" class="filterbar catalog-toolbar" aria-label="课程筛选">
  <div class="catalog-categories" role="group" aria-label="课程分类快捷筛选">${categoryTabs}</div>
  <div class="catalog-toolbar-controls">
   <details class="catalog-filter-menu">
    <summary class="catalog-filter-trigger" data-active="${Boolean(filterCount)}">${ic('filter')}筛选${filterCount?`<span class="catalog-filter-count">${filterCount}</span>`:''}</summary>
    <div class="catalog-filter-fields">
     ${select('required','学习性质',['必修','选修'])}
     ${select('st','学习状态',['未开始','进行中','已完成'])}
     ${select('dept','发布部门',depts)}
     ${tags.length?select('tag','课程标签',tags):''}
    </div>
   </details>
   <div class="course-sort"><select data-filter="sort" aria-label="课程排序" data-sort-icon>${['最新发布','最热学习','完成率'].map(v=>opt(v,f.sort)).join('')}</select></div>
   ${f.cat||filters||f.sort!=='最新发布'?action('重置','reset-filters'):''}
   ${uiSearch({cls:'catalog-search',name:'query',value:f.q,placeholder:'搜索课程或讲师',label:'搜索课程名称或讲师',submitText:'搜索'})}
  </div>
 </form></div>${filters}`+(db.length?`<div class="coursegrid catalog-grid">${db.map(c=>courseCard(c)).join('')}</div>`:empty(all.length?'没有找到符合条件的课程，请调整筛选。':'暂无可学习的课程。'))
 }
 function myView(){
  const list=S.courses.filter(visible),certificates=S.certificates||[];
  const group={'进行中':list.filter(c=>hasLearningActivity(c)&&progress(c)<100),
   '已完成':list.filter(c=>progress(c)===100),'必修任务':list.filter(myTask)};
  if(connected)group['结业证书']=certificates;
  const tab=Object.hasOwn(group,transient.group)?transient.group:'进行中';
  const tabs=`<div class="tabbar">${Object.keys(group).map(s=>`<button class="tab ${s===tab?'sel':''}" data-act="group" data-val="${s}" aria-pressed="${s===tab}">${s} (${group[s].length})</button>`).join('')}</div>`;
  let content;
  if(tab==='结业证书'){
   const page=sliceList('certificates',certificates,12,'张');
   content=certificates.length?panel('已获得证书',recordTable(['课程','姓名','发证日期','证书编号','状态'],
    page.items.map(c=>[esc(c.title),esc(c.name),esc(c.issued),esc(c.id),chip('已获得','success')]))+page.footer)
    :empty('完成启用证书的课程并通过测验后，证书会显示在这里。',linkBtn('浏览课程',href('courses')));
  }else{
   content=group[tab].length?`<div class="coursegrid catalog-grid">${group[tab].map(c=>courseCard(c,{showProgress:true})).join('')}</div>`
    :empty('这里还没有课程。',linkBtn('浏览课程',href('courses')));
  }
  return cardHead('我的学习','查看学习进度、必修课程和结业证书。')+tabs+content;
 }
 function taskView(){
  const tabs=['待完成','已逾期','已完成','已结束'];
  const groups={'待完成':[],'已逾期':[],'已完成':[],'已结束':[]};
  for(const task of mine()){
   const key=!taskOpen(task)?'已结束':taskDone(task)?'已完成':days(task)<0?'已逾期':'待完成';
   groups[key].push(task);
  }
  const tab=transient.task;
  const entries=groups[tab].map(task=>{
   const c=course(task.course),closed=!taskOpen(task),done=taskDone(task);
   const title=task.title||c.title;
   const label=closed?'已结束':done?'已完成':remaining(task);
   const tone=closed?'neutral':done?'success':days(task)<=2?'amber':'';
   const pct=closed?(task.myTaskProgress??0):progress(c);
   const missed=!closed&&days(task)<0&&!task.late&&!done;
   const quizPending=task.quizRevision&&!closed&&!done&&!missed&&pct===100;
   return `<div class="row"><span class="badgeicon">${ic('task')}</span>
    <div class="grow"><h3>${esc(title)} ${chip(label,tone)}</h3>
     <p>${title!==c.title?`${esc(c.title)} · `:''}${task.required===false?'选修':'必修'} · ${esc(task.source)} 指派 · ${esc(task.due)} 截止 · ${closed?'结束时进度':'进度'} ${pct}%</p>
     ${task.quizRevision?'<p>完成全部章节并通过课程测验</p>':''}
     ${missed?'<p class="urgenttxt">仍可学习，本任务已停止计入完成。</p>':''}
    </div>${quizPending?btn('去测验','quiz-open','task',false,`data-id="${esc(c.id)}"`):linkBtn(closed?'查看课程':done?'复习课程':'去学习',courseLink(c))}</div>`;
  }).join('');
  return cardHead('学习任务','按截止时间安排已指派的课程。')+
   `<div class="tabbar">${tabs.map(label=>`<button class="tab ${label===tab?'sel':''}" data-act="task-tab" data-val="${label}">${label} (${groups[label].length})</button>`).join('')}</div>
    <div class="panel pad">${entries||empty('当前没有此状态的学习任务。')}</div>`;
 }
 function detailView(id){const c=course(id);if(!visible(c))return empty(c?.status==='已下架'?'该课程已下架。':'该课程暂不可访问。',linkBtn('返回课程中心',href('courses')));
 const t=courseTask(c),pc=progress(c);return cardHead(c.title,`${c.category} · ${c.dept} 发布`,linkBtn('课程中心',href('courses'),'back'))+`<div class="split"><div class="panel pad"><div class="detailhead"><div class="detailart">${courseArt(c)}</div><div class="grow">${chip(myTask(c)?'必修课程':'选修课程')}<h2>课程概览</h2><p>${esc(c.intro)}</p><p class="footnote">${esc(c.author)} 主讲 · ${c.chapters.length} 个章节 · ${S.courseStats?.[c.id]?.started??people.filter(p=>learnt(c,p[0])).length} 人已开始</p>
 ${c.tags?.length?`<div class="chips">${c.tags.map(t=>chip(t,'neutral')).join('')}</div>`:''}</div></div><div class="tabbar tabsection">${['课程介绍','章节目录'].map(v=>`<button class="tab ${transient.detailTab===v?'sel':''}" data-act="detail-tab" data-val="${v}">${v}</button>`).join('')}</div>${transient.detailTab==='课程介绍'?`<h3>你将学到</h3><ul class="listplain">${c.chapters.map(ch=>`<li>${esc(ch.title)}</li>`).join('')}</ul><p class="prompt">视频需观看 ${c.threshold}% 的有效片段。课件需逐页阅读，每页至少停留 ${c.dwell} 秒。全部章节达标后，课程自动完成。</p>`:c.chapters.map((ch,i)=>`<a class="row" href="${href('learn',id,ch.id)}"><span class="tileicon">${ic(ch.kind==='video'?'video':'ppt')}</span><div class="grow"><b>${i+1}. ${esc(ch.title)}</b><p>${ch.kind==='video'?'视频 · '+time(ch.duration||0):'课件 · '+ch.slides.length+' 页'}</p></div>${chip(mark(id,ch.id).done?'已完成':'去学习',mark(id,ch.id).done?'success':'neutral')}</a>`).join('')}</div><aside class="panel pad sticky course-detail-progress">
   <div class="course-progress-heading"><h2>学习进度</h2><strong>${pc}%</strong></div>
   <div class="track" role="progressbar" aria-label="课程学习进度" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pc}"><i style="width:${pc}%"></i></div>
   <div class="course-progress-task">${t?`<p class="footnote">${esc(t.source)} 指派 · ${esc(t.due)} 截止</p>
    <p class="footnote">${taskDone(t)?'任务已完成':remaining(t)}${t.quizRevision?' · 需通过测验':''}</p>`:'<p class="footnote">自主选修 · 无截止日期</p>'}</div>
   ${linkBtn(pc===100?'复习课程':hasLearningActivity(c)?'继续学习':'开始学习',learnLink(c),'play',true)}
   ${platformEnabled()?`<div class="actions course-social-actions">${btn('课程测验','quiz-open','task',false,`data-id="${esc(id)}"`)}</div>`:''}
  </aside></div>`}
 const watermarkTime=new Intl.DateTimeFormat('zh-CN',{
  timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',
  hour:'2-digit',minute:'2-digit',hourCycle:'h23'
 });
 function watermarkLabel() {
  return `${displayName} · ${connected?.user.id||'离线预览'} · ${watermarkTime.format(new Date())}`;
 }
 function learningWatermark() {
  const text=esc(watermarkLabel());
  return `<div class="learning-watermark" aria-hidden="true">${Array.from({length:5},()=>`<span class="watermark-mark">${text}</span>`).join('')}</div>`;
 }
 setInterval(()=>{
  const text=watermarkLabel();
  document.querySelectorAll('.watermark-mark').forEach(mark=>{mark.textContent=text;});
 },15000);

 function videoStage(id, download, controls='', chapterProgress=null) {
  const controlsList=download?'nofullscreen noremoteplayback':'nodownload nofullscreen noremoteplayback';
  return `<div class="video-stage" data-media-stage>
   <div class="watermarked-media">
    <video id="${id}" controls playsinline preload="metadata" controlslist="${controlsList}" disablepictureinpicture disableremoteplayback></video>
    ${learningWatermark()}

   </div>
   <div class="video-toolbar" role="group" aria-label="视频播放控制" hidden>
    <input class="video-seek" data-video-control="seek" type="range" min="0" max="0" value="0" step="any" aria-label="播放进度" disabled>
    <div class="video-toolbar-row">
     <div class="video-transport">
      <button class="video-icon-button" type="button" data-video-control="play" aria-label="播放" aria-keyshortcuts="Space" title="播放（空格）">${ic('play')}</button>
      <span class="video-time" data-video-control="time">0:00 / —</span>
      ${chapterProgress===null?'':`<span class="video-learning-progress">本节学习进度 <strong id="lesson-video-progress">${chapterProgress}%</strong></span>`}
     </div>
     <div class="video-controls">
      <div class="video-audio">
       <button class="video-icon-button" type="button" data-video-control="mute" aria-label="静音" title="静音">${ic('volume')}</button>
       <input class="video-volume" data-video-control="volume" type="range" min="0" max="100" value="100" aria-label="音量">
      </div>
      ${controls}
      <button class="video-caption" type="button" data-video-control="captions" aria-pressed="false" hidden>字幕</button>
      <button type="button" class="video-fullscreen" data-act="fullscreen">
       ${ic('expand')}<span class="video-enter-fullscreen">全屏</span><span class="video-exit-fullscreen">退出全屏</span>
      </button>
     </div>
    </div>
   </div>
  </div>`;
 }

 function videoTime(seconds) {
  const hours=Math.floor(seconds/3600);
  return hours?`${hours}:${time(seconds%3600).padStart(5,'0')}`:time(seconds);
 }

 function mountVideoControls(video) {
  const stage=video.closest('.video-stage');
  const toolbar=stage.querySelector('.video-toolbar');
  const control=name=>stage.querySelector(`[data-video-control="${name}"]`);
  const play=control('play'), seek=control('seek'), clock=control('time');
  const mute=control('mute'), volume=control('volume'), captions=control('captions');
  const changeIcon=(button, label, icon)=>{
   if(button.getAttribute('aria-label')===label)return;
   button.setAttribute('aria-label',label);
   button.title=button===play?label+'（空格）':label;
   button.innerHTML=ic(icon);
  };
  const syncPlay=()=>{
   const paused=video.paused||video.ended;
   changeIcon(play,paused?'播放':'暂停',paused?'play':'pause');
  };
  const syncTime=()=>{
   const duration=Number.isFinite(video.duration)&&video.duration>0?video.duration:0;
   const position=duration?Math.min(video.currentTime,duration):0;
   const now=videoTime(position), total=duration?videoTime(duration):'—';
   seek.disabled=!duration;
   seek.max=String(duration);
   seek.value=String(position);
   seek.style.setProperty('--seek-progress',`${duration?100*position/duration:0}%`);
   seek.setAttribute('aria-valuetext',`${now} / ${total}`);
   clock.textContent=`${now} / ${total}`;
  };
  const syncVolume=()=>{
   const silent=video.muted||!video.volume;
   volume.value=String(silent?0:Math.round(video.volume*100));
   changeIcon(mute,silent?'取消静音':'静音',silent?'mute':'volume');
  };

  stage.addEventListener('pointerup',event=>{
   if(event.pointerType==='touch'&&stage.matches(':fullscreen, .media-full-window')&&
      (event.target===toolbar||!toolbar.contains(event.target)))stage.classList.toggle('video-touch-controls');
  });
  play.addEventListener('click',()=>{
   if(video.paused||video.ended)void video.play().catch(()=>{});
   else video.pause();
  });
  seek.addEventListener('input',()=>{
   if(!seek.disabled)video.currentTime=Number(seek.value);
  });
  mute.addEventListener('click',()=>{
   const silent=video.muted||!video.volume;
   if(silent&&!video.volume)video.volume=.6;
   video.muted=!silent;
  });
  volume.addEventListener('input',()=>{
   video.volume=Number(volume.value)/100;
   video.muted=!video.volume;
   syncVolume();
  });
  stage.querySelector('#speed')?.addEventListener('change',event=>{
   video.defaultPlaybackRate=video.playbackRate=Number(event.target.value);
  });

  function captionTrack(){return Array.from(video.textTracks).find(track=>['captions','subtitles'].includes(track.kind));}
  const syncCaptions=()=>{
   const track=captionTrack();
   captions.hidden=!track;
   captions.setAttribute('aria-pressed',String(track?.mode==='showing'));
  };
  captions.addEventListener('click',()=>{
   const track=captionTrack();
   if(track)track.mode=track.mode==='showing'?'disabled':'showing';
   syncCaptions();
  });
  for(const event of ['addtrack','removetrack','change'])video.textTracks.addEventListener(event,syncCaptions);
  for(const event of ['play','pause','ended','emptied'])video.addEventListener(event,syncPlay);
  for(const event of ['durationchange','timeupdate','seeked','emptied'])video.addEventListener(event,syncTime);
  video.addEventListener('volumechange',syncVolume);

  syncPlay();syncTime();syncVolume();syncCaptions();
  video.controls=false;
  toolbar.hidden=false;
 }

 function slideFullscreenButton() {
  return `<button type="button" class="btn slide-fullscreen" data-act="fullscreen">
   ${ic('expand')}<span class="slide-enter-fullscreen">全屏</span><span class="slide-exit-fullscreen">退出全屏</span>
  </button>`;
 }

 function slideContent(chapter, page, eyebrow) {
  const rendition=S.renditions?.[chapter.asset];
  if(rendition?.kind==='slides'&&page<rendition.pages)return `<img class="rendered-slide" src="/api/stream/${encodeURIComponent(chapter.asset)}/page-${page+1}.jpg" alt="第 ${page+1} 页课件" draggable="false">`;
  const slide=chapter.slides[page];
  const count=connected?.supportsLargePptx&&chapter.asset?chapter.pptImages?.[page]||0:0;
  const images=Array.from({length:count},(_,i)=>`<img src="/api/slide-image/${encodeURIComponent(chapter.asset)}/${page}/${i}" alt="第 ${page+1} 页插图 ${i+1}" draggable="false">`);
  return `<small>${esc(eyebrow)}</small><h2>${esc(slide[0])}</h2>${slide.length>1?`<p>${slide.slice(1).map(esc).join('<br>')}</p>`:''}
   ${images.length?`<div class="slide-pictures">${images.join('')}</div>`:''}`;
 }

 function qualityControl(chapter){
  const rendition=S.renditions?.[chapter.asset];
  return rendition?.quality?`<label class="video-setting">清晰度 <select id="video-quality">
   ${rendition.direct?'<option value="original">原画</option>':''}
   <option value="auto">自动</option><option value="standard">标清</option><option value="high">高清</option>
  </select></label>`:'';
 }

 function lessonVideo(course, chapter, chapterProgress) {
  const speed = `<label class="video-setting">倍速 <select id="speed">
   ${[.75,1,1.25,1.5,2].map(v=>opt(v,1,v+'×')).join('')}
  </select></label>`;
  return videoStage('video',course.download&&S.siteSettings?.videoDownload!==false,
   speed+qualityControl(chapter),chapterProgress);
 }

 function lessonDownload(course, chapter) {
  if(chapter.kind==='slides') return '<p class="footnote">PPT 课件仅支持在线预览。</p>';
  return course.download&&S.siteSettings?.videoDownload!==false
   ? '<p class="footnote">本课程允许下载视频。</p>'+btn('下载视频','download','download')
   : '<p class="footnote">讲师已设置为仅在线播放。</p>';
 }

 const learningPanels=[['笔记','learning-notes'],['资料','learning-materials']];
 const noteWrites=new Map();
 const noteTime=new Intl.DateTimeFormat('zh-CN',{
  year:'numeric',month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Asia/Shanghai'
 });

 function notesForChapter(key) {
  const notes=S.notes[key];
  if(Array.isArray(notes))return notes;
  return typeof notes==='string'&&notes.trim()?[{id:'legacy',value:notes,savedAt:S.noteSavedAt?.[key]}]:[];
 }

 function noteHistory(key) {
  const notes=notesForChapter(key);
  if(!notes.length)return '<p class="footnote">暂无笔记</p>';
  return `<ol class="note-list">${notes.map(note=>{
   const time=note.savedAt?`<time datetime="${esc(note.savedAt)}">${noteTime.format(new Date(note.savedAt))}</time>`:'历史笔记';
   return `<li><span class="note-time">${time}</span><p>${esc(note.value)}</p></li>`;
  }).join('')}</ol>`;
 }

 function updateNoteFeedback(input,error='',saved=false) {
  const panel=input.closest('#learning-notes');
  const button=panel.querySelector('[data-act="note"]');
  const feedback=panel.querySelector('.note-save-status');
  const dirty=Boolean(input.value.trim());
  const saving=noteWrites.get(input.dataset.noteKey)?.saving;
  button.disabled=saving||!dirty;
  feedback.dataset.state=error?'error':saved&&!dirty?'saved':'';
  feedback.textContent=error||(saving?'正在保存…':dirty?'有未保存的笔记':saved?'已保存':'');
 }

 async function saveLearningNote(c,ch) {
  const input=document.getElementById('note');
  const key=input.dataset.noteKey,value=input.value.trim();
  const previous=noteWrites.get(key);
  if(previous?.saving||!value)return;
  const requestId=previous?.value===value?previous.requestId:uid();
  const write={value,requestId,saving:true};
  noteWrites.set(key,write);
  updateNoteFeedback(input);
  let error='';
  try{
   const {id,savedAt}=connected?await post('note',{course:c.id,chapter:ch.id,value,requestId}):
    {id:requestId,savedAt:new Date().toISOString()};
   S.notes[key]=[{id,value,savedAt},...notesForChapter(key).filter(note=>note.id!==id)];
   if(!connected)save();
   noteWrites.delete(key);
   if(input.value.trim()===value)input.value='';
  }catch(err){
   write.saving=false;
   error=err.message||'笔记保存失败，请重试。';
  }
  finally{
   const currentInput=document.getElementById('note');
   if(currentInput?.dataset.noteKey===key){
    if(!error)document.getElementById('note-history').innerHTML=noteHistory(key);
    updateNoteFeedback(currentInput,error,!error);
   }
  }
 }

 function learningTools(course, chapter) {
  const noteKey=course.id+':'+chapter.id;
  const tabs=learningPanels.map(([label,panel])=>{
   const active=transient.learnTab===label;
   return `<button type="button" class="tab ${active?'sel':''}" data-act="learn-tab" data-val="${label}"
    aria-pressed="${active}" aria-controls="${panel}">${label}</button>`;
  }).join('');
  return `<section class="panel pad learn-bottom">
   <div class="tabbar" role="group" aria-label="课程笔记与资料">${tabs}</div>
   <div id="learning-notes" ${transient.learnTab==='笔记'?'':'hidden'}>
    <label class="field">新增笔记<textarea id="note" data-note-key="${esc(noteKey)}" placeholder="记下本节学习要点…" maxlength="8000"></textarea></label>
    <div class="actions note-actions">
     ${btn('保存笔记','note','save',false,'disabled')}
     <span class="footnote note-save-status" role="status"></span>
    </div>
    <section class="note-history" aria-labelledby="note-history-title">
     <h3 id="note-history-title">本节笔记记录</h3>
     <div id="note-history">${noteHistory(noteKey)}</div>
    </section>
   </div>
   <div id="learning-materials" ${transient.learnTab==='资料'?'':'hidden'}>${lessonDownload(course,chapter)}</div>
  </section>`;
 }

 function selectLearningTab(label) {
  const tools=document.querySelector('.learn-bottom');
  if(!tools||!learningPanels.some(([name])=>name===label))return;
  transient.learnTab=label;
  for(const button of tools.querySelectorAll('[data-act="learn-tab"]')){
   const active=button.dataset.val===label;
   button.classList.toggle('sel',active);
   button.setAttribute('aria-pressed',String(active));
   document.getElementById(button.getAttribute('aria-controls')).hidden=!active;
  }
 }

 function learningView(id,chid){const c=course(id),ch=c?.chapters.find(v=>v.id===chid);if(!visible(c)||!ch)return empty('当前章节不可访问。',linkBtn('返回课程中心',href('courses')));
 const ix=c.chapters.indexOf(ch),m=mark(id,chid);return cardHead(c.title,`第 ${ix+1} 节 / 共 ${c.chapters.length} 节 · ${ch.title}`,linkBtn('课程详情',courseLink(c),'back'))+`<div class="learnlayout"><aside class="panel pad learnlist" id="learnlist"><h2>章节目录</h2><span class="footnote learn-course-progress-label">课程总进度</span><div id="learn-progress">${bar(progress(c))}</div><hr class="rule">${c.chapters.map((v,i)=>`<a class="row ${v.id===chid?'active':''}" href="${href('learn',id,v.id)}">${ic(mark(id,v.id).done?'check':v.kind==='video'?'video':'ppt')}<span>${i+1}. ${esc(v.title)}</span></a>`).join('')}</aside><div class="panel pad media"><div class="labelrow subheading"><h2>${esc(ch.title)}</h2><span id="learn-status">${chip(m.done?'已完成':'学习中',m.done?'success':'')}</span></div>${ch.kind==='video'?lessonVideo(c,ch,Math.floor(100*fraction(c,ch,m))):`<div class="slide-stage" id="slide-stage" data-media-stage><div class="watermarked-media"><div class="deck" id="deck"></div>${learningWatermark()}</div><div class="media-bar"><div class="pages"><button class="iconbtn" data-act="slide-prev" aria-label="上一页">${ic('left')}</button><span id="page-num"></span><button class="iconbtn" data-act="slide-next" aria-label="下一页">${ic('chevr')}</button></div>${slideFullscreenButton()}</div></div><p class="footnote" id="slide-rule">每页阅读 ${c.dwell} 秒后计入完成。可用 ← → 或 PageUp / PageDown 翻页。</p>`} ${c.chapters.length>1?`<nav class="lesson-navigation" aria-label="章节切换">
     <button type="button" class="btn mobile-catalog" data-act="catalog-toggle">${ic('menu')}目录</button>
     ${ix<c.chapters.length-1?linkBtn('下一节',href('learn',id,c.chapters[ix+1].id),'chevr',true):''}
    </nav>`:''}${platformEnabled()&&progress(c)===100?`<div class="actions course-social-actions">${btn('去测验','quiz-open','task',true,`data-id="${esc(id)}"`)}</div>`:''}</div></div>${learningTools(c,ch)}`
 }
 let mediaSession=null;
 function mergeRanges(r,a,b){if(!(b>a))return r;const s=[...r,[a,b]].sort((x,y)=>x[0]-y[0]),o=[];for(const x of s){const tail=o[o.length-1];if(tail&&x[0]<=tail[1]+.05)tail[1]=Math.max(tail[1],x[1]);else o.push([...x])}return o}
 function mountLearning(c,id){const ch=c.chapters.find(v=>v.id===id),m=writableMark(c.id,id);S.touch[c.id]=Date.now();let live=true,url='',prev=null,wall=performance.now(),lastWrite=0,lastPageTime=performance.now();m.times=m.times||[];const clock=connected?beginStudy(c,ch):{ready:true};if(!connected)save();
  const noteInput=document.getElementById('note');
  noteInput.addEventListener('input',()=>updateNoteFeedback(noteInput));
  updateNoteFeedback(noteInput);
  const statusEl=document.getElementById('learn-status'), courseProgress=document.getElementById('learn-progress');
  const videoProgress=document.getElementById('lesson-video-progress'), slideRule=document.getElementById('slide-rule');
  let lastCourseProgress=-1, lastDone;
  const status=()=>{
   const currentCourseProgress=progress(c);
   const chapterProgress=Math.floor(fraction(c,ch,m)*100)+'%';
   if(lastDone!==!!m.done){
    if(statusEl)statusEl.innerHTML=chip(m.done?'已完成':'学习中',m.done?'success':'');
    setTitleCount();
    lastDone=!!m.done;
   }
   if(courseProgress&&lastCourseProgress!==currentCourseProgress){
    lastCourseProgress=currentCourseProgress;
    courseProgress.innerHTML=bar(currentCourseProgress);
   }
   if(videoProgress&&videoProgress.textContent!==chapterProgress)videoProgress.textContent=chapterProgress;
   if(slideRule){
    const text=`本节学习进度 ${chapterProgress} · 已读 ${m.times.filter(t=>t>=c.dwell).length} / ${ch.slides.length} 页`;
    if(slideRule.textContent!==text)slideRule.textContent=text;
   }
  };
  function qualifies(){if(ch.kind==='video')return (m.ranges||[]).reduce((n,[a,b])=>n+b-a,0)>=(m.duration||ch.duration)*c.threshold/100;return ch.slides.every((_,i)=>(m.times[i]||0)>=c.dwell)}
  let completionSent=false;
  function confirmCompletion(record){
   if(!live||m.done)return;
   completionSent=false;
   if(!record.done)return;
   m.done=true;m.completedAt=record.completedAt;
   toast(progress(c)===100?'课程已完成，学习任务与报表已更新':'本章节已完成');
   document.querySelector('.learnlist .row.active svg')?.replaceWith(new DOMParser().parseFromString(ic('check'),'text/html').body.firstChild);
   status();
  }
  function check(){
   if(!m.done&&!completionSent&&qualifies()){
    completionSent=true;
    if(!connected)confirmCompletion({done:true,completedAt:day()});
    save();
   }
   status();
  }
  const v=document.getElementById('video');
  function tick(){if(!live)return;const t=performance.now();
   if(!clock.ready){wall=lastPageTime=t;prev=null;return}
   if(ch.kind==='video'&&v&&Number.isFinite(v.currentTime)){const now=v.currentTime,dt=(t-wall)/1000,delta=prev===null?0:now-prev;if(!document.hidden&&!v.seeking&&delta>0&&delta<=Math.min(5,dt*v.playbackRate+.45)&&prev!==null){m.ranges=mergeRanges(m.ranges||[],prev,now);m.seconds=(m.seconds||0)+Math.min(dt,delta/(v.playbackRate||1))}if(v.readyState>0)m.position=now;if(Number.isFinite(v.duration))m.duration=v.duration;prev=now;wall=t}
   if(ch.kind==='slides'){const dt=(t-lastPageTime)/1000;lastPageTime=t;if(!document.hidden&&dt>=0&&dt<2.5&&!dlg.open){m.times[m.page]=(m.times[m.page]||0)+dt;m.seconds=(m.seconds||0)+dt}}
   check();if(t-lastWrite>15000){save();lastWrite=t}
  }
  function showPage(n){if(!ch.slides.length)return;m.page=Math.max(0,Math.min(n,ch.slides.length-1));document.getElementById('deck').innerHTML=slideContent(ch,m.page,'知序学堂 / '+c.category);document.getElementById('page-num').textContent=`${m.page+1} / ${ch.slides.length}`;document.querySelector('[data-act="slide-prev"]').disabled=m.page===0;document.querySelector('[data-act="slide-next"]').disabled=m.page===ch.slides.length-1;lastPageTime=performance.now();save()}
  if(ch.kind==='slides')showPage(m.page||0);
  else if(v){mountVideoControls(v);let resume=m.position||0,resumePlaying=false;v.addEventListener('loadedmetadata',()=>{v.currentTime=resume>=v.duration-.5?0:Math.min(resume,v.duration);if(resumePlaying){resumePlaying=false;void v.play().catch(()=>{});}prev=null;m.duration=v.duration;wall=performance.now()});
   v.onseeking=()=>{prev=null;wall=performance.now()};v.onseeked=()=>{prev=v.currentTime;wall=performance.now()};v.onplay=()=>{prev=v.currentTime;wall=performance.now()};v.onpause=()=>{tick();save()};v.ontimeupdate=tick;v.onended=()=>{tick();save()};v.onerror=()=>{if(live)toast('视频暂时无法播放，请重新打开章节或检查上传文件')};
   if(ch.asset&&connected){
    const base='/api/stream/'+encodeURIComponent(ch.asset)+'/';
    const selection=document.getElementById('video-quality');
    const original='/api/media/'+encodeURIComponent(ch.asset);
    const pick=()=>{
     const quality=selection?.value;
     if(!quality||quality==='original')return original;
     if(quality==='auto')return base+(v.canPlayType('application/vnd.apple.mpegurl')?'master.m3u8':'standard.mp4');
     return base+quality+'.mp4';
    };
    if(selection)selection.addEventListener('change',()=>{resume=v.currentTime;resumePlaying=!v.paused;v.src=pick();save();});
    if(ch.captions){
     const track=document.createElement('track');
     track.kind='subtitles';track.label='课程字幕';track.srclang='zh';
     track.src='/api/media/'+encodeURIComponent(ch.captions);
     v.append(track);
    }
    v.src=pick();
   }else if(ch.asset)getBlob(ch.asset).then(b=>{if(!live)return;if(!b)throw Error();url=URL.createObjectURL(b);v.src=url}).catch(()=>{if(live)toast('当前浏览器未找到该视频资源')});else v.src=mediaUrl(ch.src);
  }
  status();const t=setInterval(tick,500);const onHide=()=>{tick();save();prev=null;lastPageTime=performance.now()};window.addEventListener('pagehide',onHide);document.addEventListener('visibilitychange',onHide);
  mediaSession={c,ch,m,clock,tick,showPage,check,qualifies,confirmCompletion};cleanup=()=>{tick();live=false;clearInterval(t);save();if(v){v.onpause=null;v.ontimeupdate=null;v.onended=null;v.pause()}if(url)URL.revokeObjectURL(url);window.removeEventListener('pagehide',onHide);document.removeEventListener('visibilitychange',onHide);mediaSession=null}
 }

