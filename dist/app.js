
 const paths={
 home:'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z',
 grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 copy:'M8 8h12v13H8z M16 8V3H4v13h4',
 book:'M12 6c-3-2-6-2.5-10-2v15c4-.5 7 0 10 2 3-2 6-2.5 10-2V4c-4-.5-7 0-10 2zm0 0v15',
 task:'M8 5H5v16h14V5h-3 M9 3h6v4H9z M8 13l3 3 5-6',
 edit:'M4 20h16 M5 15l-1 4 4-1L20 6l-3-3z M14 6l3 3',
 chart:'M3 3v18h18 M7 17v-6 M12 17V7 M17 17v-9',
 assign:'M4 3h12v5 M4 3v18h14v-4 M7 8h5 M7 12h3 M14 12h8m-3-3 3 3-3 3',
 bell:'M18 8a6 6 0 0 0-12 0c0 7-3 8-3 9h18c0-1-3-2-3-9z M10 20a2 2 0 0 0 4 0',
 search:'M20 20l-5-5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0z',
 filter:'M4 6h16M7 12h10m-7 6h4',
 cal:'M4 5h16v16H4z M4 10h16 M8 3v4m8-4v4 M8 14h2m4 0h2',
 chevr:'m9 5 7 7-7 7',left:'m15 5-7 7 7 7',down:'m5 9 7 7 7-7',
 arrowUp:'M12 20V4m-5 5 5-5 5 5',arrowDown:'M12 4v16m-5-5 5 5 5-5',
 pin:'M16 3v6l3 4v2H5v-2l3-4V3 M6 3h12 M12 15v6',
 star:'m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8-6.2-3.2L5.8 21 7 14.2 2 9.3l6.9-1z',
 spark:'m12 2 2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6z',
 layers:'m2 8 10-5 10 5-10 5z M3 12l9 5 9-5 M3 16l9 5 9-5',
 play:'m8 4 12 8-12 8z',pause:'M9 5v14m6-14v14',
 volume:'M11 5 6 9H3v6h3l5 4z M15 9a4 4 0 0 1 0 6m3-9a8 8 0 0 1 0 12',
 mute:'M11 5 6 9H3v6h3l5 4z M15 9l6 6m0-6-6 6',video:'M3 5h18v14H3z M10 9l5 3-5 3z',
 ppt:'M3 3h18v14H3z M12 17v4m-4 1 4-3 4 3 M7 12l3-3 3 2 4-4',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z M12 6v6l4 2',
 people:'M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0z M17 4a4 4 0 0 1 0 7m1 4a5 5 0 0 1 3 5',
 check:'m4 12 5 5L20 6', plus:'M12 5v14 M5 12h14',x:'m5 5 14 14M19 5 5 19',menu:'M3 6h18M3 12h18M3 18h18',
 ban:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M6.2 6.2l11.6 11.6',
 flag:'M5 21V3c5-3 9 3 15 0v11c-6 3-10-3-15 0',user:'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M3 21c1-9 17-9 18 0',
 logout:'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4 M16 17l5-5-5-5 M21 12H9',
 settings:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2',
 sidebar:'M3 4h18v16H3z M9 4v16',
 expand:'M3 9V3h6m6 0h6v6 M21 15v6h-6 M9 21H3v-6',save:'M4 3h14l3 3v15H3V3z M7 3v6h9V3 M7 20v-7h10v7',
 download:'M12 3v12m-5-5 5 5 5-5 M4 16v5h16v-5',folder:'M3 5h7l2 3h9v12H3z',clip:'M8 4h12v17H4V8z M4 8h4V4',back:'m10 5-7 7 7 7 M3 12h18',sort:'M7 4v16m-4-4 4 4 4-4 M13 6h8m-8 5h6m-6 5h4',
 shield:'M12 2l8 4v6c0 5-4 8-8 10-4-2-8-5-8-10V6z M8 12l3 3 5-6',info:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z M12 11v6 M12 7v1',
 trash:'M4 6h16 M7 6l1 15h8l1-15 M9 6V3h6v3',up:'m5 15 7-7 7 7',notice:'M4 9h5l10-5v15L9 14H4z M6 14l1 6h3l-1-6',file:'M5 2h9l5 5v15H5z M14 2v6h5 M8 12h8m-8 4h8'
 };
 const ic=n=>`<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[n]||paths.book}"/></svg>`;
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const siteBrand=()=>esc(S?.loginCopy?.siteTitle||'知序学堂');
 const brandWordmark=()=>`<span class="oen-wordmark" aria-hidden="true"><strong>${siteBrand()}</strong><small>ORANGE<br>ENGLISH</small></span>`;
 const brandLockup=()=>{
  const revision=Number(S?.brandLogo)||0;
  const home=href(hasManagementWorkspace()?'admin-home':'home');
  const label=`aria-label="${siteBrand()}首页"`;
  if(revision)return `<a class="brand brand-logo" href="${home}" ${label}><img class="sidebar-logo" src="/login-logo?v=${revision}" alt=""></a>`;
  return `<a class="brand oen-lockup" href="${home}" ${label}>${brandWordmark()}</a>`;
 };
 const mediaUrl=k=>globalThis.embeddedAcademyVideos?.[k]||k;
 const href=(r,...p)=>'#/'+[r,...p.map(encodeURIComponent)].join('/');
 const course=id=>S.courses.find(c=>c.id===id);
 const courseLink=c=>href('courses',c.id);
 const current=()=>location.hash.slice(1).split('?')[0].split('/').filter(Boolean).map(v=>{try{return decodeURIComponent(v)}catch{return v}});
 const go=(r,...ids)=>{const h=href(r,...ids);if(location.hash===h)render();else location.hash=h};
 const btn=(label,act,icon='',primary=false,more='')=>`<button type="button" class="btn ${primary?'primary':''}" data-act="${act}" ${more}>${icon?ic(icon):''}${label}</button>`;
 const linkBtn=(label,url,icon='',primary=false)=>`<a class="btn ${primary?'primary':''}" href="${url}">${icon?ic(icon):''}${label}</a>`;
 const action=(label,act,attrs='')=>`<button type="button" class="linkbtn" data-act="${act}" ${attrs}>${label}</button>`;
 let rowActionsId=0;
 function rowActions(label,items) {
  if(!items.trim())return '—';
  const id='row-actions-'+(++rowActionsId);
  return `<button type="button" class="btn row-action-trigger" popovertarget="${id}" aria-label="${esc(label)}的更多操作">更多${ic('down')}</button>
   <div id="${id}" class="dropdown-popup row-action-menu" popover="auto">${items}</div>`;
 }
 function filterTags(items, actionName) {
  const tags=items.filter(([,label])=>label);
  if(!tags.length)return '';
  return `<div class="filter-tags" role="group" aria-label="已选筛选条件">${tags.map(([key,label])=>
   `<button type="button" class="filter-tag" data-act="${actionName}" data-val="${key}" aria-label="移除 ${esc(label)}">
    <span>${esc(label)}</span><i aria-hidden="true">${ic('x')}</i>
   </button>`).join('')}</div>`;
 }
 const opt=(v,selected,label=v)=>`<option value="${esc(v)}" ${v===selected?'selected':''}>${esc(label)}</option>`;
 function headFilter(cls, name, current, choices, shown, active){
  return `<span class="head-filter${active?' is-active':''}"><span class="head-filter-text">${esc(shown)}</span><select class="${cls}" name="${esc(name)}" aria-label="${esc(shown)}">${choices.map(([value,label])=>opt(value,current,label)).join('')}</select></span>`;
 }
 const art=k=>`<canvas data-art="${Object.hasOwn(palettes,k)?k:'cloud'}" aria-hidden="true"></canvas>`;
 const chip=(s,style='')=>`<span class="chip ${style}">${esc(s)}</span>`;
 const bar=n=>`<div class="progressline"><span class="track"><i style="width:${n}%"></i></span><small>${n}%</small></div>`;
 const empty=(s,extra='')=>`<div class="empty">${ic('book')}<p>${esc(s)}</p>${extra}</div>`;
 const cardHead=(title,desc,extra='')=>`<div class="introhead"><div><h1>${esc(title)}</h1>${desc?`<p>${esc(desc)}</p>`:''}</div>${extra}</div>`;
 const sectionHead=(title,more='')=>`<div class="sec-title"><h2>${title}</h2>${more}</div>`;
 const listPages = new Map();
 let pendingPageFocus = '';
 function pageControls(key, page, total, pageSize, unit='条') {
  const pages = Math.ceil(total/pageSize);
  if(pages<=1)return '';
  const first = Math.min(Math.max(1,page-2), Math.max(1,pages-4));
  const numbers = Array.from({length:Math.min(5,pages)},(_,i)=>first+i);
  const button = (value,label,content,disabled=false) =>
   `<button type="button" class="list-page-button" data-act="list-page" data-val="${value}" aria-label="${label}" ${disabled?'disabled':''} ${label===`第 ${page} 页`?'aria-current="page"':''}>${content}</button>`;
  return `<nav class="list-pagination" data-list-key="${key}" aria-label="列表分页">
   <span class="list-page-summary" aria-live="polite">${(page-1)*pageSize+1}–${Math.min(page*pageSize,total)} / 共 ${total} ${unit}</span>
   <div class="list-page-buttons">
    ${button(1,'第一页','«',page===1)}${button(page-1,'上一页',ic('left'),page===1)}
    ${numbers.map(n=>button(n,`第 ${n} 页`,n)).join('')}
    ${button(page+1,'下一页',ic('chevr'),page===pages)}${button(pages,'最后一页','»',page===pages)}
   </div>
  </nav>`;
 }
 function sliceList(key, all, pageSize=12, unit='条') {
  const page = Math.min(listPages.get(key)||1, Math.max(1,Math.ceil(all.length/pageSize)));
  listPages.set(key,page);
  const offset = (page-1)*pageSize;
  return {items:all.slice(offset,offset+pageSize),footer:pageControls(key,page,all.length,pageSize,unit)};
 }
 function restorePageFocus(key) {
  if(pendingPageFocus!==key)return;
  pendingPageFocus='';
  const current=document.querySelector(`[data-list-key="${key}"] [aria-current="page"]`);
  (current || document.getElementById('main'))?.focus({preventScroll:true});
 }
 const sideLink=(r,name,ico,active,badge='')=>`<a class="navlink" href="${href(r)}" ${active===r?'aria-current="page"':''} title="${name}"><span class="navicon">${ic(ico)}</span><span class="nav-label">${name}</span>${badge?`<span class="badgecount">${badge}</span>`:''}</a>`;
 let S;try{S=connected?connected.state:(JSON.parse(localStorage.getItem(STATE_KEY))||seedState())}catch{S=seedState()}
 const save=()=>{if(connected){queueStudyWrite();return}try{localStorage.setItem(STATE_KEY,JSON.stringify(S))}catch{toast('浏览器存储已满，本次修改仅在当前页面有效')}};
 const uid=()=>crypto.randomUUID?.()||Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join(''); const nextId=uid;
 let myDept=connected?.user.dept||'解决方案部';
 let displayName=connected?.user.name||'林悦',initial=esc(displayName.slice(-1));
 const roleNames=()=>S.roles?.length?S.roles:(S.role?[S.role]:['普通用户']);
 const shownRoles=list=>{
  const roles=(list&&list.length?list:['普通用户']).filter(Boolean);
  const duties=roles.filter(role=>role!=='普通用户');
  return duties.length?duties:['普通用户'];
 };
 const roleLabel=()=>shownRoles(roleNames()).join('、');
 const grants=()=>S.grants||[];
 const dataScope=()=>S.dataScope??(['培训管理员','超级管理员','审计只读'].includes(S.role)?'all':S.role==='部门管理员'?'department':'own');
 const leadDepts=()=>S.managedDepts?.length?S.managedDepts:[myDept];
 function grantCoversCourse(grant,course){
  if(grant.scope==='all')return true;
  if(grant.scope==='department')return leadDepts().includes(course.dept);
  return course.owner==='me';
 }
 const dutyGrants=()=>grants().filter(grant=>grant.permissions.some(item=>item==='course.edit'||item==='course.publish'));
 const allAdmin=()=>dutyGrants().length?dutyGrants().some(grant=>grant.scope==='all'):dataScope()==='all';
 const canEdit=()=>S.permissions?.includes('course.edit')??['培训管理员','超级管理员','部门管理员'].includes(S.role);
 const canPublish=()=>S.permissions?.includes('course.publish')??['培训管理员','超级管理员','部门管理员'].includes(S.role);
 const canAssign=()=>S.permissions?.includes('task.assign')??canPublish();
 const canReport=()=>S.permissions?.includes('report.view')??!roleNames().every(role=>role==='普通用户');
 const canManageUsers=()=>!!connected&&Array.isArray(S.accounts)&&Array.isArray(S.rolePolicies);
 const isSuperAdmin=()=>roleNames().includes('超级管理员');
 const hasManagementWorkspace=()=>canEdit()||canAssign()||canReport()||canManageUsers()||canOperate()||canSetCatalog();
 const scope=c=>dutyGrants().length?dutyGrants().some(grant=>grantCoversCourse(grant,c)):allAdmin()||(dataScope()==='department'?leadDepts().includes(c.dept):c.owner==='me');
 const scopedPerson=p=>{
  const relevant=grants().filter(grant=>grant.permissions.includes('report.view')||grant.permissions.includes('task.assign'));
  if(!relevant.length)return dataScope()!=='department'||leadDepts().includes(p[2]);
  return relevant.some(grant=>grant.scope==='all'||(grant.scope==='department'?leadDepts().includes(p[2]):p[0]==='me'));
 };
 const visible=c=>!!c&&c.status==='已发布'&&(c.visible==='全公司'||c.visible===myDept);
 const mark=(id,ch,person='me')=>S.records[[person,id,ch].join(':')]||{};
 const writableMark=(id,ch)=>S.records[['me',id,ch].join(':')]??={};
 function fraction(c,ch,m){if(m.done)return 1;if(ch.kind==='video')return Math.min(.99,(m.ranges||[]).reduce((n,[a,b])=>n+b-a,0)/(m.duration||ch.duration||1));return Math.min(.99,(m.times||[]).reduce((n,t)=>n+Math.min(1,(t||0)/(c.dwell||1)),0)/Math.max(1,ch.slides.length))}
 const progress=(c,p='me')=>c?.chapters.length?Math.floor(100*c.chapters.reduce((n,ch)=>n+fraction(c,ch,mark(c.id,ch.id,p)),0)/c.chapters.length):0;
 const learnt=(c,p='me')=>c?.chapters.some(ch=>Object.keys(mark(c.id,ch.id,p)).length);
 const duration=(c,p='me')=>c.chapters.reduce((n,ch)=>n+(mark(c.id,ch.id,p).seconds||0),0);
 const time=s=>`${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,'0')}`;
 const firstCh=c=>c.chapters.find(ch=>!mark(c.id,ch.id).done)||c.chapters[0];
 const learnLink=c=>href('learn',c.id,firstCh(c)?.id||'');
 const taskOpen=t=>!t.state||t.state==='active';
 const mine=()=>S.tasks.filter(t=>t.state!=='withdrawn'&&t.people.includes('me')&&visible(course(t.course))).sort((a,b)=>a.due.localeCompare(b.due));
 const days=t=>Math.round((Date.parse(t.due+'T00:00:00Z')-Date.parse(day()+'T00:00:00Z'))/86400000);
 const remaining=t=>days(t)<0?`逾期 ${-days(t)} 天`:days(t)===0?'今日截止':`剩余 ${days(t)} 天`;
 const taskDone=(t,p='me')=>{if(t.completedPeople)return t.completedPeople.includes(p);const c=course(t.course);if(!c||progress(c,p)<100)return false;const finished=c.chapters.map(ch=>mark(c.id,ch.id,p).completedAt||day()).sort().at(-1);return t.late||finished<=t.due};
 const courseTask=(c,requiredOnly=false)=>{
  const tasks=mine().filter(t=>taskOpen(t)&&t.course===c.id&&(!requiredOnly||t.required!==false));
  return tasks.find(t=>!taskDone(t))||tasks[0];
 };
 const myTask=c=>courseTask(c,true);
 const notice=(title,body)=>S.notices.unshift({id:uid(),title,body,read:false,date:day()});
 let transient={hero:0,rec:'全部',group:'进行中',task:'待完成',q:'',cat:'',tag:'',st:'',required:'',dept:'',sort:'最新发布',learnTab:'笔记',detailTab:'课程介绍',report:'部门汇总',reportDept:'',reportCourse:'',reportTask:'',steps:0};
 let cleanup=()=>{},timer;
 function toast(s){const el=document.getElementById('toast');el.textContent=s;el.classList.add('show');clearTimeout(timer);timer=setTimeout(()=>el.classList.remove('show'),2600)}
 const dlg=document.getElementById('dialog');
 function stopDialogMedia(){
  dlg.querySelectorAll('video, audio').forEach(media=>{
   media.pause();
   media.removeAttribute('src');
   media.querySelectorAll('source').forEach(node=>node.remove());
   media.load();
  });
 }
 function modal(t,html){stopDialogMedia();dlg.setAttribute('aria-labelledby','dialog-heading');dlg.innerHTML=`<div class="dialogtitle"><h2 id="dialog-heading">${esc(t)}</h2><button type="button" class="iconbtn" aria-label="关闭" data-act="close">${ic('x')}</button></div><div class="dialogbody">${html}</div>`;mountDropdowns(dlg);if(!dlg.open)dlg.showModal();refreshArt()}
 const closeModal=()=>{if(dlg.open)dlg.close()};
 dlg.addEventListener('close',stopDialogMedia);
 const confirmationImpact=(name,detail)=>`<div class="confirmation-impact"><strong>${esc(name)}</strong><p>${esc(detail)}</p></div>`;
 const reportable=()=>{
  if(S.reportCourses)return S.courses.filter(c=>S.reportCourses.includes(c.id));
  const list=grants().filter(grant=>grant.permissions.includes('report.view'));
  if(!list.length)return S.courses.filter(c=>scope(c)||(dataScope()==='department'&&(leadDepts().includes(c.dept)||leadDepts().includes(c.visible)||visible(c))));
  return S.courses.filter(c=>list.some(grant=>grant.scope==='all'||(grant.scope==='department'?leadDepts().includes(c.dept)||leadDepts().includes(c.visible)||visible(c):c.owner==='me')));
 };
 const SIDEBAR_KEY='zhixu.academy.sidebar-collapsed';
 let sidebarCollapsed=false;
 try{sidebarCollapsed=localStorage.getItem(SIDEBAR_KEY)==='1'}catch{}
 const appleSearchShortcut=/^(Mac|iPhone|iPad|iPod)/i.test(navigator.userAgentData?.platform||navigator.platform||'');
 const searchShortcut=appleSearchShortcut?'⌘ K':'Ctrl + K';
 const searchKeyShortcuts=appleSearchShortcut?'Meta+K':'Control+K';
 const navViewport=window.matchMedia('(max-width: 800px)');

 function updateNavigation(){
  const toggle=document.querySelector('.nav-toggle');
  if(!toggle)return;
  const mobile=navViewport.matches;
  const expanded=mobile?document.body.classList.contains('menuopen'):!sidebarCollapsed;
  const label=expanded?'收起导航':mobile?'打开导航':'展开导航';
  document.querySelector('.area').inert=mobile&&expanded;
  toggle.setAttribute('aria-expanded',String(expanded));
  toggle.setAttribute('aria-label',label);
  toggle.title=label;
 }

 function setMobileMenu(open){
  if(!navViewport.matches)return;
  document.body.classList.toggle('menuopen',open);
  updateNavigation();
  document.querySelector(open?'.mobile-close':'.nav-toggle')?.focus();
 }

 function toggleNavigation(){
  if(navViewport.matches){setMobileMenu(!document.body.classList.contains('menuopen'));return}
  sidebarCollapsed=!sidebarCollapsed;
  document.getElementById('shell').classList.toggle('nav-collapsed',sidebarCollapsed);
  updateNavigation();
  try{localStorage.setItem(SIDEBAR_KEY,sidebarCollapsed?'1':'0')}catch{}
 }

 navViewport.addEventListener('change',()=>{
  document.body.classList.remove('menuopen');
  updateNavigation();
 });

 function adminNavigation(active){
  const work=[
   ['editor','课程管理','ppt',canEdit()],
   ['assign','任务管理','assign',canAssign()],
   ['reports','学习报表','chart',canReport()],
   ['resources','资源库','folder',platformEnabled()&&canEdit()],
   ['path-admin','学习路径','layers',platformEnabled()&&Array.isArray(S.managedPaths)],
   ['operations','运营管理','notice',canOperate()]
  ].filter(([, , , allowed])=>allowed);
  const people=[
   ['departments','部门管理','people',canManageDepartments()],
   ['users','用户管理','user',canManageUsers()],
   ['roles','角色权限','shield',canManageUsers()]
  ].filter(([, , , allowed])=>allowed);
  const settings=[
   ['site-settings','全站设置','settings',canManageUsers()&&isSuperAdmin()&&(!!S.siteSettings||!!S.loginCopy)],
   ['dingtalk','钉钉设置','people',isSuperAdmin()],
   ['audit','操作日志','clock',isSuperAdmin()]
  ].filter(([, , , allowed])=>allowed);
  const home=hasManagementWorkspace()?sideLink('admin-home','管理概览','home',active):'';
  const links=items=>items.map(([route,label,icon])=>sideLink(route,label,icon,active)).join('');
  const group=(label,items)=>items.length?`<div class="navgroup admin"><span>${label}</span></div>${links(items)}`:'';
  if(!home&&!work.length&&!people.length&&!settings.length)return '';
  return `${home||work.length?'<div class="navgroup admin"><span>管理后台</span></div>':''}${home}${links(work)}${group('组织权限',people)}${group('系统设置',settings)}`;
 }

 const navNames={'admin-home':'管理概览',home:'学习首页',courses:'课程中心','my-learning':'我的学习',tasks:'学习任务',paths:'学习路径','path-admin':'学习路径',learn:'课程学习',editor:'课程管理',assign:'任务管理',reports:'学习报表',users:'用户管理',roles:'角色权限','login-copy':'全站设置','site-settings':'全站设置',dingtalk:'钉钉设置','catalog-settings':'分类与标签',departments:'部门管理',audit:'操作日志',operations:'运营管理',resources:'资源库',notifications:'通知中心',profile:'个人设置'};
 function render(){
  if(current()[0]==='operations'&&current()[1]==='audit'){location.replace(href('audit'));return;}
  if(current()[0]==='catalog-settings'&&current()[1]==='department'){location.replace(href('departments'));return;}
  cleanup();cleanup=()=>{};closeModal();document.body.classList.remove('menuopen');
  const pageScroll=window.scrollY;
  const [r=hasManagementWorkspace()?'admin-home':'home',id,ch,fragment]=current(),adminRoute=['admin-home','editor','assign','reports','users','roles','departments','login-copy','site-settings','dingtalk','catalog-settings','audit','operations','resources','path-admin'].includes(r),admin=adminRoute&&hasManagementWorkspace(),active=r==='learn'?'courses':r==='login-copy'?'site-settings':r==='catalog-settings'?'editor':r;
  let title=navNames[r]||'页面不存在';if(r==='courses'&&id)title='课程详情';if(r==='editor'&&id)title=ch==='detail'?'课程详情':'课程编辑';if(r==='catalog-settings')title=catalogLabels[courseCatalogKinds().includes(id)?id:courseCatalogKinds()[0]]||'课程管理';
  document.title=title+' · '+siteBrand();
  const num=mine().filter(t=>taskOpen(t)&&!taskDone(t)).length,unread=S.notices.filter(n=>!n.read).length;
  const shell=document.getElementById('shell');
  const previousNav=shell.querySelector('.side-scroll');
  const navScroll=previousNav?.scrollTop??0;
  const focusedRoute=previousNav?.querySelector('.navlink:focus')?.getAttribute('href');
  shell.classList.toggle('nav-collapsed',sidebarCollapsed);
  shell.classList.toggle('management-space',admin);
  shell.innerHTML=`<div class="shell"><button class="mobileveil" data-act="close-nav" aria-hidden="true" tabindex="-1"></button><aside class="sidebar" id="primary-sidebar">${brandLockup()}<button class="iconbtn mobile-close" type="button" data-act="close-nav" aria-label="收起导航">${ic('x')}</button><nav class="side-scroll" aria-label="主导航"><div class="navgroup"><span>学习空间</span></div>${sideLink('home','学习首页','home',active)}${sideLink('courses','课程中心','grid',active)}${sideLink('my-learning','我的学习','book',active)}${sideLink('tasks','学习任务','task',active,num)}${Array.isArray(S.paths)?sideLink('paths','学习路径','layers',active):''}${adminNavigation(active)}</nav><div class="sidefoot"><button class="user-box" data-act="profile" aria-label="个人设置" title="个人设置"><span class="avatar">${accountAvatar()}</span><span class="user-info"><b>${esc(displayName)}</b><small>${esc(myDept)} · ${esc(roleLabel())}</small></span>${ic('down')}</button></div></aside><div class="area"><header class="topbar"><div class="crumb"><button type="button" class="iconbtn nav-toggle" data-act="toggle-nav" aria-controls="primary-sidebar"><span class="desktop-nav-icon">${ic('sidebar')}</span><span class="mobile-nav-icon">${ic('menu')}</span></button><span class="workspace-label">${admin?'管理后台':'学习空间'}</span></div><div class="topactions"><form class="globalsearch filter-query" id="global-form">${ic('search')}<input type="search" aria-label="全局搜索课程" aria-keyshortcuts="${searchKeyShortcuts}" name="query" placeholder="搜索课程、讲师…" autocomplete="off"><kbd aria-hidden="true">${searchShortcut}</kbd></form><button class="iconbtn" data-act="notifications" aria-label="通知中心，${unread}条未读">${ic('bell')}${unread?'<i class="notice-dot"></i>':''}</button><span class="topdivider"></span><button type="button" class="avatar topavatar" popovertarget="account-menu" aria-label="账户菜单" aria-haspopup="menu">${accountAvatar()}</button><div id="account-menu" class="dropdown-popup row-action-menu account-menu" popover="auto" role="menu"><div class="account-menu-head"><b>${esc(displayName)}</b><small>${esc(myDept)} · ${esc(roleLabel())}</small></div><button type="button" class="btn" role="menuitem" data-act="profile">${ic('user')}个人设置</button>${connected?'<div class="menu-divider"></div><button type="button" class="btn" role="menuitem" data-act="logout" data-danger>'+ic('logout')+'退出</button>':''}</div></div></header><main tabindex="-1" class="content" id="main"></main></div></div>`;
  updateNavigation();
  const navigation=shell.querySelector('.side-scroll');
  navigation.scrollTop=navScroll;
  if(focusedRoute&&!navViewport.matches){
   const link=[...navigation.querySelectorAll('.navlink')].find(item=>item.getAttribute('href')===focusedRoute);
   link?.focus({preventScroll:true});
  }
  const main=document.getElementById('main');
  const allowed=r==='admin-home'?hasManagementWorkspace():r==='editor'?canEdit():r==='assign'?canAssign():r==='reports'?canReport():r==='login-copy'||r==='site-settings'?canManageUsers()&&isSuperAdmin():r==='dingtalk'?isSuperAdmin():['users','roles'].includes(r)?canManageUsers():r==='catalog-settings'?canSetCatalog():r==='departments'?canManageDepartments():r==='audit'?isSuperAdmin():r==='operations'?canOperate():r==='resources'?platformEnabled()&&canEdit():r==='paths'?platformEnabled()&&Array.isArray(S.paths):r==='path-admin'?platformEnabled()&&Array.isArray(S.managedPaths):true;
  if(!allowed)main.innerHTML=empty('当前角色没有此页面的访问权限。',linkBtn('返回学习首页',href('home')));
  else switch(r){case 'admin-home':main.innerHTML=managementView();break;case 'home':main.innerHTML=homeView();break;case 'courses':main.innerHTML=id?detailView(id):catalogView();break;case 'learn':main.innerHTML=learningView(id,ch);break;case 'tasks':main.innerHTML=taskView();break;case 'my-learning':main.innerHTML=myView();break;case 'paths':main.innerHTML=pathsView(id,false);break;case 'path-admin':main.innerHTML=pathsView(id,true);break;case 'editor':main.innerHTML=ch==='detail'?adminCourseDetails(id):editorView(id,ch,fragment);break;case 'assign':main.innerHTML=id?taskDetailView(id):assignView();break;case 'reports':main.innerHTML=reportView();break;case 'users':main.innerHTML=usersView();break;case 'roles':main.innerHTML=rolesView(id);break;case 'catalog-settings':main.innerHTML=catalogSettingsView(id);break;case 'departments':main.innerHTML=departmentSettingsView();break;case 'site-settings':case 'login-copy':main.innerHTML=siteSettingsView(r==='login-copy'?'login':id);break;case 'dingtalk':main.innerHTML=dingtalkSettingsView();break;case 'operations':main.innerHTML=operationsView();break;case 'audit':main.innerHTML=auditLogView();break;case 'resources':main.innerHTML=resourcesView();break;case 'notifications':main.innerHTML=notificationsView();break;case 'profile':main.innerHTML=profileView();break;default:main.innerHTML=empty('页面不存在',linkBtn('返回学习首页',href('home')))}
  if(r==='profile')mountProfile(main);
  if(allowed&&r==='assign'&&id)mountTaskDetail(main,id);
  mountDropdowns(main);
  refreshArt();refreshCourseCovers();if(allowed&&r==='home')mountHomeHero();if(allowed&&['operations','audit','resources','editor'].includes(r))loadPlatformView();if(allowed&&r==='learn'&&visible(course(id))&&course(id).chapters.some(c=>c.id===ch))mountLearning(course(id),ch);
  window.scrollTo(0,pageScroll);
 }
 function setTitleCount(){
  const badge=document.querySelector('.navlink[href="#/tasks"] .badgecount');
  if(!badge)return;
  const count=mine().filter(t=>taskOpen(t)&&!taskDone(t)).length;
  badge.textContent=count;
  badge.hidden=count===0;
 }
 function notificationsView(){return cardHead('通知中心','查看任务指派、课程更新和学习提醒。',S.notices.some(n=>!n.read)?btn('全部标为已读','read-all','check'):'')+`<div class="panel pad">${S.notices.map(n=>`<div class="row"><span class="tileicon">${ic('notice')}</span><div class="grow"><h3>${esc(n.title)} ${n.read?'':chip('未读')}</h3><p>${esc(n.body)}</p><small>${esc(n.date)}</small></div>${n.read?'':action('标为已读','read',`data-id="${esc(n.id)}"`)}</div>`).join('')||empty('暂无通知')}</div>`}
