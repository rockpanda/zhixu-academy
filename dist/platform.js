 const catalogLabels={category:'课程分类',department:'部门',tag:'课程标签'};
 const assetStates={original:'原件可用',direct:'原画可播放',queued:'等待转换',working:'转换中',ready:'转换完成',failed:'转换失败'};
 const optionalVideoStates={queued:'原画可播放 · 等待生成清晰度',working:'原画可播放 · 正在生成清晰度',
  ready:'原画及标清 / 高清可播放',failed:'原画可播放 · 清晰度生成失败'};
 const pptxPreviewStates={original:'可预览',queued:'可预览 · 等待生成原版式',working:'可预览 · 正在生成原版式',
  ready:'原版式已就绪',failed:'可预览 · 原版式生成失败'};
 const conversionActions={original:'生成预览',direct:'生成标清 / 高清',failed:'重试转换'};
 const conversionStages={
  prepare:'准备课件',
  'inspect-video':'检测播放格式',
  'office-pdf':'导出 PDF',
  'page-images':'生成逐页预览',
  'standard-video':'生成标清视频',
  'high-video':'生成高清视频',
  'video-poster':'生成视频封面'
 };
 function resourceProgressLabel(item) {
  const label=(item.direct&&optionalVideoStates[item.storage])||(item.quickPreview&&pptxPreviewStates[item.storage])||assetStates[item.storage]||'状态未知';
  const stage=conversionStages[item.stage];
  return stage&&(item.storage==='working'||item.storage==='failed')?label+' · '+stage:label;
 }
 const platformEnabled=()=>!!connected?.supportsOperations;
 const canOperate=()=>platformEnabled()&&S.operationsManager;
 const courseCatalogKinds=()=>(S.catalogKinds||[]).filter(kind=>kind!=='department');
 const canSetCatalog=()=>platformEnabled()&&courseCatalogKinds().length>0;
 const canManageDepartments=()=>platformEnabled()&&(S.catalogKinds||[]).includes('department');
 const panel=(title,html)=>`<section class="panel pad platform-section">${sectionHead(title)}${html}</section>`;
 const platformForm=(op,fields,label='保存',danger=false,cancelable=true)=>`<form class="platform-form" data-operation="${op}">
  ${fields}<p class="error" role="alert" hidden></p>
  <div class="actions account-form-actions">${cancelable?btn('取消','close'):''}<button class="btn ${danger?'danger':'primary'}">${label}</button></div></form>`;
 const hiddenValue=(name,value)=>`<input type="hidden" name="${name}" value="${esc(value)}">`;
 const identity=item=>hiddenValue('id',item?.id||uid())+(item?.revision?hiddenValue('revision',item.revision):'');
 const fieldText=(name,label,value='',max=80)=>`<label class="field">${label}<input name="${name}" maxlength="${max}" value="${esc(value)}" required></label>`;
 const fieldArea=(name,label,value='',max=800,required=true)=>`<label class="field">${label}<textarea name="${name}" maxlength="${max}" ${required?'required':''}>${esc(value)}</textarea></label>`;
 const checkbox=(name,label,state)=>`<label class="check"><input name="${name}" type="checkbox" ${state?'checked':''}>${label}</label>`;
 const audienceField=value=>`<label class="field">可见范围<select name="audience">${['全公司',...depts].map(d=>opt(d,value||'全公司')).join('')}</select></label>`;
 const platformTabs=(route,tabs,current)=>`<nav class="tabbar platform-tabs">${tabs.map(([id,label])=>`<a class="tab ${id===current?'sel':''}" href="${href(route,id)}" ${id===current?'aria-current="page"':''}>${label}</a>`).join('')}</nav>`;

 function courseModuleTabs(current){
  const kinds=courseCatalogKinds();
  if(!kinds.length)return '';
  const items=[['courses','课程',href('editor')],...kinds.map(kind=>[kind,catalogLabels[kind],href('catalog-settings',kind)])];
  return `<nav class="tabbar course-module-tabs" aria-label="课程管理">${items.map(([id,label,url])=>
   `<a class="tab ${id===current?'sel':''}" href="${url}" ${id===current?'aria-current="page"':''}>${label}</a>`).join('')}</nav>`;
 }

 function catalogSettingsView(section){
  const kinds=courseCatalogKinds();
  const kind=kinds.includes(section)?section:kinds[0];
  if(!kind)return empty('当前账号不能维护课程分类或标签。');
  const items={category:subjects,tag:tags}[kind]||[];
  const page=sliceList('catalog-'+kind,items,12,'项');
  const courses=new Map();
  const values=c=>kind==='category'?[c.category]:(c.tags||[]);
  for(const course of S.courses){
   const draft=S.edits[course.id];
   for(const name of new Set([...values(course),...(draft?values(draft):[])])){
    courses.set(name,(courses.get(name)||0)+1);
   }
  }
  const label=catalogLabels[kind];
  const rows=page.items.map(name=>{
   const source=`data-kind="${kind}" data-name="${esc(name)}"`;
   return `<tr><td><strong>${esc(name)}</strong></td><td>${courses.get(name)||0}</td>
    <td>${rowActions(name,btn('改名','catalog-rename','edit',false,source)+btn('删除','catalog-delete','trash',false,`${source} data-danger`))}</td></tr>`;
  }).join('');
  return `<div class="admin-course-page">${cardHead('课程管理','分类和标签供课程筛选、编辑使用，课程数包含可见课程及其草稿。',btn('新增'+label,'catalog-add','plus',true,`data-kind="${kind}"`))}
   ${courseModuleTabs(kind)}
   <section class="panel pad accounts-panel">${sectionHead(`${label} <span class="count">${items.length}</span>`)}
    ${rows?table(['名称','课程','操作'],rows):empty('暂无'+label+'。')}${page.footer}</section></div>`;
 }

 function departmentSettingsView(){
  const page=sliceList('catalog-department',depts,12,'个');
  const courses=new Map(),accounts=new Map();
  for(const course of S.courses){
   const draft=S.edits[course.id];
   for(const name of new Set([course.dept,draft?.dept].filter(Boolean))){
    courses.set(name,(courses.get(name)||0)+1);
   }
  }
  for(const user of S.accounts||[]){
   if(user.status!=='removed')accounts.set(user.dept,(accounts.get(user.dept)||0)+1);
  }
  const rows=page.items.map(name=>{
   const source=`data-kind="department" data-name="${esc(name)}"`;
   return `<tr><td><strong>${esc(name)}</strong></td><td>${accounts.get(name)||0}</td><td>${courses.get(name)||0}</td>
    <td>${rowActions(name,btn('改名','catalog-rename','edit',false,source)+btn('删除','catalog-delete','trash',false,`${source} data-danger`))}</td></tr>`;
  }).join('');
  return cardHead('部门管理','部门决定账号归属，以及课程、任务和报表能看到的数据范围。',btn('新增部门','catalog-add','plus',true,'data-kind="department"'))+
   `<section class="panel pad accounts-panel">${sectionHead(`部门列表 <span class="count">${depts.length}</span>`)}
    ${rows?table(['部门','账号','课程','操作'],rows):empty('暂无部门。')}${page.footer}</section>`;
 }

 async function editCatalog(kind,name,act){
  const title=(act==='delete'?'删除':act==='rename'?'改名':'新增')+catalogLabels[kind];
  const fields=hiddenValue('kind',kind)+hiddenValue('action',act)+hiddenValue('old',name||'');
  let used=[];
  if(act==='delete'){
   used=await requestJson('/api/catalog-references?kind='+encodeURIComponent(kind)+'&name='+encodeURIComponent(name));
  }
  const shown=used.slice(0,12);
  const referenceTone=detail=>detail==='回收站'?'amber':detail==='已发布'?'success':'neutral';
  const references=shown.length?`<ul class="reference-list">${shown.map(item=>
   `<li><strong>${esc(item.label)}</strong>${chip(item.detail,referenceTone(item.detail))}</li>`).join('')}${used.length>shown.length?`<li class="reference-more">另有 ${used.length-shown.length} 项</li>`:''}</ul>`:'';
  modal(title,platformForm('catalog',fields+(act==='delete'?
    confirmationImpact(name,used.length?'删除前需要先处理下面这些引用。':'删除后将从相应的筛选和编辑选项中移除。')+references
    :fieldText('name','名称',name,40)),act==='delete'?'确认删除':'保存',act==='delete'));
  if(used.length)dlg.querySelector('.platform-form button:not([type])').disabled=true;
 }

 function operationsView(){
  const page=sliceList('announcements',S.announcements||[]);
  const rows=page.items.map(item=>[
   `<strong>${esc(item.title)}</strong>`,esc(item.audience),
   chip(item.published?'已发布':'草稿',item.published?'success':'neutral')+(item.pinned?' '+chip('置顶'):''),
   esc(item.updated),rowActions(item.title,
    btn('编辑','bulletin-edit','edit',false,`data-id="${esc(item.id)}"`)+
    btn('删除','bulletin-remove','trash',false,`data-id="${esc(item.id)}" data-danger`))
  ]);
  return cardHead('运营管理','向学员发布公告。',btn('新建公告','bulletin-new','plus',true))+
   panel('公告',rows.length?recordTable(['标题','受众','状态','更新时间','操作'],rows,true)+page.footer:empty('暂无公告。'));
 }

 function auditLogView(){
  return cardHead('操作日志','查看账号、课程和设置的变更记录。')+
   panel('操作记录','<div data-platform-load="audit" aria-live="polite">正在加载…</div>');
 }

 function siteSettingsView(section){
  const hasRules=!!S.siteSettings, hasLogin=!!S.loginCopy;
  const active=section==='login'&&hasLogin?'login':hasRules?'rules':'login';
  const tabs=[
   hasRules?['rules','学习规则',href('site-settings')]:null,
   hasLogin?['login','登录页',href('login-copy')]:null,
  ].filter(Boolean);
  const tabbar=tabs.length>1?`<nav class="tabbar platform-tabs" aria-label="全站设置">${tabs.map(([key,label,url])=>
   `<a class="tab ${key===active?'sel':''}" href="${url}" ${key===active?'aria-current="page"':''}>${label}</a>`).join('')}</nav>`:'';
  if(active==='login'){
   return cardHead('全站设置','配置登录页标题、欢迎语与展示图片。')+tabbar+loginCopyView();
  }
  const s=S.siteSettings||{};
  const reminder=(s.reminderDays||[3,1]).join(',');
  const fields=hiddenValue('revision',s.revision||1)+
   `<div class="formgrid">
     <label class="field">视频完成阈值（%）<input type="number" name="threshold" min="50" max="100" value="${esc(s.threshold??90)}" required></label>
     <label class="field">课件每页停留（秒）<input type="number" name="dwell" min="1" max="120" value="${esc(s.dwell??2)}" required></label>
    </div>
    <label class="field">任务催办提前天数（逗号分隔）<input name="reminderDays" value="${esc(reminder)}" placeholder="3,1" required></label>
    <label class="field">课程回收站保留天数<select name="courseTrashRetentionDays">${[0,7,30,90].map(d=>opt(d,s.courseTrashRetentionDays||0,d?d+' 天':'关闭自动清理')).join('')}</select></label>`;
  return cardHead('全站设置','配置全站通用的视频、课件、任务催办与回收站规则。')+tabbar+
   panel('学习规则',platformForm('site-settings',fields,'保存学习规则',false,false));
 }
 let dingtalkRemote=null;
 let dingtalkSecretDraft='';
 function rememberDingtalkForm(){
  const form=document.querySelector('[data-operation="dingtalk-config"]');
  if(!form||!S.dingtalkStatus)return;
  const data=new FormData(form);
  dingtalkSecretDraft=String(data.get('appSecret')||'');
  S.dingtalkStatus=Object.assign({},S.dingtalkStatus,{
   enabled:data.has('enabled'),
   appKey:String(data.get('appKey')||''),
   corpId:String(data.get('corpId')||'')
  });
 }
 function dingtalkSettingsView(){
  const map=S.dingtalkDeptMap||[];
  const status=S.dingtalkStatus||{};
  const saved=new Map(map.map(item=>[String(item.ding_dept_id), item.dept_name]));
  const secretHint=status.hasSecret?'已保存，不修改请留空':'从钉钉应用里复制';
  const ready=status.enabled&&status.hasSecret&&!status.mock?'<p class="footnote">登录页已经会出现「钉钉登录」。</p>':'';
  const demo=status.mock?'<p class="footnote">当前是演示，不会连接真正的钉钉。</p>':'';
  const form=`<form class="platform-form" data-operation="dingtalk-config">
    <label class="check"><input name="enabled" type="checkbox" ${status.enabled?'checked':''}>允许用钉钉登录</label>
    <label class="field">应用 Key<input name="appKey" maxlength="128" autocomplete="off" value="${esc(status.appKey||'')}"><small>打开钉钉应用，复制 AppKey。</small></label>
    <label class="field">应用密钥<input name="appSecret" type="password" maxlength="256" autocomplete="new-password" value="${esc(dingtalkSecretDraft)}" placeholder="${esc(secretHint)}"><small>复制 AppSecret。保存后不再显示。</small></label>
    <label class="field">企业 ID<input name="corpId" maxlength="128" autocomplete="off" value="${esc(status.corpId||'')}" placeholder="选填"><small>复制 CorpId。填上以后，只有本公司员工能登录。</small></label>
    <p class="error" role="alert" hidden></p>
    ${ready}${demo}
    <div class="actions"><a class="btn" href="https://open-dev.dingtalk.com/" target="_blank" rel="noopener noreferrer">打开钉钉开放平台</a><button class="btn primary">保存</button></div>
   </form>`;
  const callback=status.redirectUri?`<div class="dingtalk-copy"><label class="field">回调地址<input id="dingtalk-callback" readonly value="${esc(status.redirectUri)}"></label>${btn('复制地址','dingtalk-copy')}</div>`:'<p class="footnote">请用员工实际打开的网址进入本页，地址会显示在这里。</p>';
  const remoteRows=(dingtalkRemote||[]).map(item=>{
   const chosen=saved.get(String(item.id))||(depts.includes(item.name)?item.name:'');
   return `<div class="dingtalk-dept-row" data-ding-id="${esc(item.id)}"><span>${esc(item.name)}</span><select data-ding-dept aria-label="${esc(item.name)} 对应的部门">${opt('',chosen,'先不对应')}${depts.map(d=>opt(d,chosen)).join('')}</select></div>`;
  }).join('');
  const current=map.length?`<ul class="dingtalk-current">${map.map(item=>`<li>${esc(item.dept_name)}<span>钉钉部门 ${esc(item.ding_dept_id)}</span></li>`).join('')}</ul>`:'<p class="footnote">还没有对应。读取部门后，在下拉里选择。</p>';
  const picker=dingtalkRemote?`${dingtalkRemote.length?`<div class="dingtalk-dept-head"><span>钉钉里的部门</span><span>本平台的部门</span></div>${remoteRows}<div class="actions">${btn('保存对应','dingtalk-map-save','save',true)}</div>`:'<p class="footnote">没有读到部门。</p>'}`:current;
  const manualRows=map.map(item=>`<div class="formgrid dingtalk-map-row">
    <label class="field">钉钉部门编号<input data-ding-id maxlength="64" value="${esc(item.ding_dept_id)}"></label>
    <label class="field">对应到<select data-ding-dept>${depts.map(d=>opt(d,item.dept_name)).join('')}</select></label>
    ${action('移除','dingtalk-map-remove')}
   </div>`).join('');
  const departments=depts.length?`<div class="actions">${btn('读取钉钉部门','dingtalk-departments','',!dingtalkRemote)}${btn('手动填写编号','dingtalk-manual')}</div>${picker}
    <div id="dingtalk-manual" hidden>
     <div id="dingtalk-map-list">${manualRows}</div>
     <div class="actions">${btn('添加一行','dingtalk-map-add','plus')}${btn('保存对应','dingtalk-map-save','save',true)}</div>
    </div>`:`<p class="footnote">先把本平台的部门建好，再回来选择。</p><div class="actions">${linkBtn('去部门管理',href('departments'))}</div>`;
  return cardHead('钉钉设置','员工可以用钉钉扫码登录。按顺序做完三步即可。')+
   panel('1. 填写钉钉应用',form)+
   panel('2. 把地址交给钉钉',`${callback}<ol class="dingtalk-guide"><li>打开刚才那个钉钉应用。</li><li>找到回调地址，粘贴上面的地址并保存。</li><li>打开通讯录的读取权限。</li></ol><div class="actions">${btn('检查是否连上','dingtalk-test')}</div>`)+
   panel('3. 对应部门',`<p class="footnote">读取钉钉里的部门，再选择它对应到本平台的哪个部门。没选上的员工暂时不能登录。</p>${departments}`);
 }

 function pathsView(section,manage=false){
  const items=manage?(S.managedPaths||[]):(S.paths||[]);
  const list=href(manage?'path-admin':'paths');
  if(section&&section!=='list'){
   const item=items.find(p=>p.id===section);
   if(!item)return empty('学习路径不存在。',linkBtn('返回路径列表',list));
   const courses=(item.courseIds||[]).map(id=>course(id)).filter(Boolean);
   const done=courses.filter(c=>progress(c)===100).length;
   return cardHead(item.title,item.intro||'按顺序完成路径中的课程。',linkBtn('返回',list,'back'))+
    `<section class="panel pad"><p class="meta">${manage?esc(item.audience)+' · ':''}${done} / ${courses.length} 门已完成</p>
     ${courses.map((c,i)=>`<a class="row" href="${courseLink(c)}"><span class="tileicon">${ic('book')}</span>
      <div class="grow"><b>${i+1}. ${esc(c.title)}</b><p>${progress(c)}%</p></div>${chip(progress(c)===100?'已完成':'未完成',progress(c)===100?'success':'neutral')}</a>`).join('')||empty('路径中还没有可用课程。')}
    </section>`;
  }
  if(!manage){
   const cards=items.map(item=>{
    const courses=(item.courseIds||[]).map(id=>course(id)).filter(Boolean);
    const done=courses.filter(c=>progress(c)===100).length;
    const finished=courses.length>0&&done===courses.length;
    return `<a class="row" href="${href('paths',item.id)}"><span class="tileicon">${ic('layers')}</span>
     <div class="grow"><b>${esc(item.title)}</b><p>${done} / ${courses.length} 门已完成</p></div>
     ${chip(finished?'已完成':'去学习',finished?'success':'neutral')}</a>`;
   }).join('');
   return cardHead('学习路径','按岗位或主题串联多门课程。')+
    `<section class="panel pad">${cards||empty('暂无学习路径。')}</section>`;
  }
  const header=btn('新建路径','path-edit','plus',true);
  const page=sliceList('paths',items,10);
  const rows=page.items.map(item=>[
   `<a href="${href('path-admin',item.id)}"><strong>${esc(item.title)}</strong></a>`,
   esc(item.audience),`${(item.courseIds||[]).length} 门`,chip(item.published?'已发布':'草稿',item.published?'success':'neutral'),
   rowActions(item.title,
    btn('编辑','path-edit','edit',false,`data-id="${esc(item.id)}"`)+
    btn(item.published?'取消发布':'发布','path-publish',item.published?'x':'check',false,`data-id="${esc(item.id)}"`)+
    btn('删除','path-remove','trash',false,`data-id="${esc(item.id)}" data-danger`))
  ]);
  return cardHead('学习路径','按岗位或主题串联多门课程。',header)+
   `<section class="panel pad">${rows.length?recordTable(['名称','可见范围','课程数','状态','操作'],rows,true)+page.footer:empty('暂无学习路径。')}</section>`;
 }

 function pathDialog(item,removing=false){
  const current=item||{id:uid(),title:'',intro:'',audience:'全公司',published:false,courseIds:[],revision:0};
  if(removing){
   modal('删除学习路径',platformForm('path',identity(current)+hiddenValue('remove',true)+
    confirmationImpact(current.title,'删除后学员将无法再看到该路径。'),'确认删除',true));
   return;
  }
  const courses=S.courses.filter(c=>c.status==='已发布').map(c=>({id:c.id,label:c.title,detail:c.dept}));
  modal(item?'编辑学习路径':'新建学习路径',platformForm('path',identity(current)+
   fieldText('title','路径名称',current.title,80)+
   fieldArea('intro','简介',current.intro||'',500,false)+
   audienceField(current.audience)+
   hiddenValue('published',current.published?'1':'')+
   uiChoiceList({name:'courseIds',legend:'包含课程（按勾选顺序）',items:courses,searchable:true,selected:current.courseIds||[],emptyText:'暂无已发布课程。'}),
   '保存路径'));
  bindUiChoiceSearch(dlg);
 }

 function bulletinDialog(item,remove){
  if(remove&&!item)return;
  modal(remove?'删除公告':item?'编辑公告':'新建公告',platformForm('announcement',identity(item)+
   (remove?hiddenValue('remove','1')+confirmationImpact(item.title,'删除后公告会从公告列表移除，受众不会再收到此公告。此前已送达的通知保留。'):
    fieldText('title','标题',item?.title)+fieldArea('content','正文',item?.content,3000)+audienceField(item?.audience)+
    checkbox('pinned','首页置顶',item?.pinned)+checkbox('published','发布公告并通知受众',item?.published)),remove?'确认删除':'保存公告',remove));
 }

 let libraryItems=[], libraryCategories=[], libraryCanManage=false;
 const libraryQuery={q:'',type:'',status:'',category:''};
 let libraryUploadReport=null;
 function libraryNameKey(name){return String(name||'').trim().toLowerCase();}
 let libraryUploadTimer;
 function libraryUploadMarkup(){
  const report=libraryUploadReport;
  if(!report)return '<div id="library-upload-status" class="library-upload-result" role="status" hidden></div>';
  const percent=Number.isFinite(report.percent)?Math.max(0,Math.min(100,Math.round(report.percent))):null;
  const bar=percent===null?'':`<div class="library-upload-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${percent}"><i style="width:${percent}%"></i></div>`;
  const ratio=percent===null?'':`<strong>${percent}%</strong>`;
  const file=report.file?`<p class="library-upload-file">${esc(report.file)}</p>`:'';
  const list=report.items.length?`<ul>${report.items.map(item=>`<li><span>${esc(item.name)}</span><em>${esc(item.reason)}</em></li>`).join('')}</ul>`:'';
  const close=`<button type="button" class="iconbtn library-upload-close" data-act="library-upload-dismiss" aria-label="关闭">${ic('x')}</button>`;
  return `<div id="library-upload-status" class="library-upload-result${report.tone?` is-${report.tone}`:''}" role="status"><div class="library-upload-head"><b>${esc(report.title)}</b><span class="library-upload-tools">${ratio}${close}</span></div>${file}${bar}${list}</div>`;
 }
 function showLibraryUpload(report){
  clearTimeout(libraryUploadTimer);
  libraryUploadReport=report;
  const node=document.getElementById('library-upload-status');
  if(!node)return;
  const next=document.createElement('template');
  next.innerHTML=libraryUploadMarkup();
  node.replaceWith(next.content.firstChild);
  if(report&&report.percent==null&&report.tone!=='error'){
   libraryUploadTimer=setTimeout(()=>{if(libraryUploadReport===report)showLibraryUpload(null);},8000);
  }
 }
 function resourcesView(){
  const accept=`.mp4,.webm,.pptx${connected?.supportsConversion?',.pdf':''}`;
  return cardHead('资源库','按分类整理课件，搜索、预览，并删除没有被课程引用的文件。')+
   `<p class="footnote">支持 MP4、WebM、PPTX${connected?.supportsConversion?' 和 PDF':''}，单个最大 ${courseUploadLimit}。每个文件可选一个分类。课程编辑里可以直接引用。</p>
   ${libraryUploadMarkup()}
   <div class="resource-panel">${panel('课件与素材','<div data-platform-load="library" aria-live="polite">正在加载…</div>')}</div>
   <input type="file" id="library-upload" hidden multiple accept="${accept}">`;
 }
 function libraryTools(){
  return `<div class="library-toolbar-actions">
    ${uiSearch({cls:'library-filters',name:'q',value:libraryQuery.q,placeholder:'搜索文件名',label:'搜索文件名'})}
    ${libraryCanManage?btn('管理分类','library-categories','folder'):''}
    ${btn('批量上传','library-upload-pick','plus',true)}
   </div>`;
 }
 function filteredLibrary(rows){
  const q=libraryQuery.q.trim().toLowerCase();
  return rows.filter(it=>{
   if(String(it.mime||'').startsWith('image/')||it.filename.toLowerCase()==='course-frame.jpg')return false;
   if(q&&!it.filename.toLowerCase().includes(q))return false;
   const video=String(it.mime||'').startsWith('video/');
   if(libraryQuery.type==='video'&&!video)return false;
   if(libraryQuery.type==='slides'&&video)return false;
   if(libraryQuery.status&&it.storage!==libraryQuery.status)return false;
   if(libraryQuery.category==='none'&&it.category)return false;
   if(libraryQuery.category&&libraryQuery.category!=='none'&&it.category!==libraryQuery.category)return false;
   return true;
  });
 }
 function libraryElapsed(value){
  const time=Date.parse(value);
  if(!value||Number.isNaN(time))return '';
  const minutes=Math.max(0,Math.floor((Date.now()-time)/60000));
  if(minutes<1)return '不到 1 分钟';
  if(minutes<60)return `${minutes} 分钟`;
  return `${Math.floor(minutes/60)} 小时 ${minutes%60} 分钟`;
 }
 function libraryConversionNote(rows){
  const active=rows.filter(item=>item.attachable&&['queued','working','failed'].includes(item.storage));
  if(!active.length)return '';
  const working=active.find(item=>item.storage==='working');
  const queued=active.filter(item=>item.storage==='queued').length;
  const failed=active.filter(item=>item.storage==='failed').length;
  const parts=[];
  if(working){
   const stage=conversionStages[working.stage]||'处理中';
   const waited=libraryElapsed(working.updated);
   parts.push(`正在转换「${working.filename}」（${stage}${waited?`，已进行 ${waited}`:''}）。一次只处理一个文件，大视频会比较久。`);
   if(queued)parts.push(`还有 ${queued} 个在排队。`);
  }else if(queued)parts.push(`${queued} 个课件在排队，会按顺序处理。一次只转换一个文件。`);
  if(failed)parts.push(`${failed} 个转换失败，可点该行的「重试」。`);
  const action=working?btn('重新排队','queue-resource','',false,`data-id="${esc(working.id)}" data-name="${esc(working.filename)}" data-requeue="1"`):'';
  return uiBanner(`<p>${esc(parts.join(''))}</p>${action}`,{cls:'library-conversion-note'});
 }
 function libraryTime(value){
  const date=new Date(value);
  if(!value||Number.isNaN(date.getTime()))return '—';
  const pad=number=>String(number).padStart(2,'0');
  return `${date.getFullYear()}-${pad(date.getMonth()+1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
 }
 function resourceTable(items, offset=0){
  if(!libraryItems.length)return empty('暂无上传资源。可点击「批量上传」添加课件。');
  const typeChoices=[['', '全部'],['video','视频'],['slides','课件']];
  const statusChoices=[['', '状态'],...Object.entries(assetStates)];
  const categoryChoices=[['', '分类'],['none','未分类'],...libraryCategories.map(c=>[c.id,c.name])];
  const shown=(choices,current,idle)=>choices.find(([value])=>value===current)?.[1]||idle;
  const body=items.length?items.map((it,index)=>{
   const convert=connected?.supportsConversion&&it.attachable&&Object.hasOwn(conversionActions,it.storage)?
    btn(it.direct&&it.storage==='failed'?'重试生成清晰度':conversionActions[it.storage],'queue-resource','file',false,`data-id="${esc(it.id)}"`):'';
   const retry=it.storage==='failed'&&connected?.supportsConversion&&it.attachable?btn('重试','queue-resource','',false,`data-id="${esc(it.id)}"`):'';
   const remove=it.deletable?btn('删除','delete-resource','trash',false,`data-id="${esc(it.id)}" data-name="${esc(it.filename)}" data-danger`):'';
   const rename=it.canRename?btn('改名','library-rename','edit',false,`data-id="${esc(it.id)}"`):'';
   const categorize=btn('分类','library-categorize','folder',false,`data-id="${esc(it.id)}"`);
   const download=btn('下载','library-download','download',false,`data-id="${esc(it.id)}"`);
   const filename=`<strong class="library-name${it.filename.length>18?' is-long':''}" ${it.filename.length>18?`title="${esc(it.filename)}"`:''}><span>${esc(it.filename)}</span></strong>`;
   const status=chip(resourceProgressLabel(it),it.direct||it.quickPreview||it.storage==='ready'?'success':['queued','working','failed'].includes(it.storage)?'amber':'neutral');
   const references=it.courses.map(c=>`<a class="linkbtn" href="${href('editor',c.id,'detail')}">${esc(c.title)}</a>`).join(' · ')||'—';
   const actions=btn('预览','library-preview','play',false,`data-id="${esc(it.id)}"`)+retry+
    rowActions(it.filename,download+rename+categorize+convert+remove);
   return `<tr role="row">
    ${listCell('',`<span class="library-index">${offset+index+1}</span>`)}
    ${listCell('',filename)}${listCell('分类',esc(it.categoryName||'—'))}${listCell('',status)}
    ${listCell('引用课程',references)}${listCell('上传人',esc(it.ownerName||'—'))}
    ${listCell('上传时间',libraryTime(it.created),'class="library-time"')}
    ${listCell('大小',`${(it.size/1024/1024).toFixed(1)} MB`)}
    ${listCell('',actions,'class="library-actions"')}
   </tr>`;
  }).join(''):'<tr><td class="library-none" colspan="9">没有符合筛选条件的资源。</td></tr>';
  const typeShown=libraryQuery.type?shown(typeChoices,libraryQuery.type,'文件'):'文件';
  return table(['序号','文件','分类','状态','引用课程','上传人','上传时间','大小','操作'],body,'mobile-library')
   .replace('<th>文件</th>',`<th>${headFilter('library-head-filter','type',libraryQuery.type,typeChoices,typeShown,Boolean(libraryQuery.type))}</th>`)
   .replace('<th>分类</th>',`<th>${headFilter('library-head-filter','category',libraryQuery.category,categoryChoices,shown(categoryChoices,libraryQuery.category,'分类'),Boolean(libraryQuery.category))}</th>`)
   .replace('<th>状态</th>',`<th>${headFilter('library-head-filter','status',libraryQuery.status,statusChoices,shown(statusChoices,libraryQuery.status,'状态'),Boolean(libraryQuery.status))}</th>`);
 }
 async function uploadLibraryFiles(files){
  if(!files?.length||uploading)return;
  const list=[...files];
  uploading=true;
  let known=libraryItems;
  if(!known.length){try{known=await requestJson('/api/library');}catch{known=[];}}
  const existing=new Set(known.map(item=>libraryNameKey(item.filename)).filter(Boolean));
  const seen=new Set();
  const duplicates=[];
  for(const file of list){
   const key=libraryNameKey(file.name);
   if(!key)continue;
   if(existing.has(key))duplicates.push({file,reason:'资源库已有同名文件，将另外保存为新文件'});
   else if(seen.has(key))duplicates.push({file,reason:'本次选择了多个同名文件，将另外保存为新文件'});
   seen.add(key);
  }
  const duplicateOf=new Map(duplicates.map(item=>[item.file,item.reason]));
  const saved=[],failed=[];
  const noticeItems=()=>[
   ...saved.map(item=>({name:item.name,reason:item.reason})),
   ...failed.map(item=>({name:item.name,reason:item.reason})),
   ...duplicates.filter(item=>!saved.some(row=>row.file===item.file)&&!failed.some(row=>row.file===item.file)).map(item=>({name:item.file.name,reason:item.reason})),
  ];
  const paint=(title,extra={})=>showLibraryUpload({title,tone:extra.tone||'',file:extra.file||'',percent:extra.percent,items:noticeItems()});
  paint(duplicates.length?`准备上传 ${list.length} 个，其中 ${duplicates.length} 个同名`:`准备上传 ${list.length} 个文件`,{tone:duplicates.length?'warn':''});
  let done=0;
  try{
   for(let index=0;index<list.length;index++){
    const file=list[index];
    const place=`${index+1} / ${list.length}`;
    const ext=file.name.split('.').pop().toLowerCase();
    const ok=ext==='pptx'||(ext==='pdf'&&connected?.supportsConversion)||['mp4','webm'].includes(ext);
    if(!ok){failed.push({file,name:file.name,reason:'不支持的文件'});paint(`正在上传 ${place}`,{tone:'error',file:file.name});continue;}
    if(file.size>courseUploadMaxBytes){failed.push({file,name:file.name,reason:'超过上传上限'});paint(`正在上传 ${place}`,{tone:'error',file:file.name});continue;}
    try{
     let duration;
     if(['mp4','webm'].includes(ext)&&!connected?.supportsConversion)duration=await videoDuration(file);
     await uploadToService(file,{duration,updateStatus:message=>{
      const matched=String(message).match(/(\d+)%/);
      const checking=message.includes('检测');
      paint(checking?`正在检查 ${place}`:`正在上传 ${place}`,{
       tone:failed.length?'error':'',
       file:file.name,
       percent:matched?Number(matched[1]):checking?100:0,
      });
     }});
     done++;
     if(duplicateOf.has(file))saved.push({file,name:file.name,reason:duplicateOf.get(file).replace('将另外','已另外')});
    }catch(error){
     failed.push({file,name:file.name,reason:error.message||'上传失败'});
    }
   }
   const parts=[];
   if(done)parts.push(`已上传 ${done} 个`);
   if(saved.length)parts.push(`${saved.length} 个同名`);
   if(failed.length)parts.push(`失败 ${failed.length} 个`);
   const title=`${parts.join('，')}。`;
   showLibraryUpload({title,tone:failed.length?'error':saved.length?'warn':'',items:[
    ...saved.map(item=>({name:item.name,reason:item.reason})),
    ...failed.map(item=>({name:item.name,reason:item.reason})),
   ]});
   if(done)refreshLibraryPage?.();
   toast(saved.length?`${title.replace(/。$/,'')}，同名文件已另外保存`:(failed.length?title.replace(/。$/,''):`已上传 ${done} 个资源`));
  }finally{uploading=false;}
 }
 function auditTable(items){
  return items.length?recordTable(['时间','操作者','操作','对象'],items.map(row=>[
   esc(new Date(row.created).toLocaleString('zh-CN')),esc(row.actor),esc(row.action),esc(row.object)
  ])):empty('暂无操作记录。');
 }
 async function loadAuditPage(target) {
  const requested=listPages.get('audit')||1;
  const request=String(Number(target.dataset.request||0)+1);
  target.dataset.request=request;
  target.setAttribute('aria-busy','true');
  const current=()=>target.isConnected&&target.dataset.request===request;
  try{
   const result=await requestJson('/api/audit?page='+requested);
   if(!current())return;
   listPages.set('audit',result.page);
   target.dataset.loadedPage=result.page;
   target.innerHTML=auditTable(result.items)+pageControls('audit',result.page,result.total,result.pageSize);
   restorePageFocus('audit');
  }catch(error){
   if(!current())return;
   listPages.set('audit',Number(target.dataset.loadedPage||1));
   if(target.dataset.loadedPage)toast(error.message);
   else target.textContent=error.message;
   restorePageFocus('audit');
  }finally{
   if(current())target.removeAttribute('aria-busy');
  }
 }
 function updateConversionSummaries(rows) {
  const byId=new Map(rows.map(item=>[item.id,item]));
  document.querySelectorAll('[data-conversion-asset]').forEach(node=>{
   const item=byId.get(node.dataset.conversionAsset);
   const text=item?resourceProgressLabel(item):'';
   if(node.textContent!==text)node.textContent=text;
  });
  document.querySelectorAll('[data-conversion-assets]').forEach(node=>{
   const assets=node.dataset.conversionAssets.split(',').map(id=>byId.get(id));
   const type=node.dataset.conversionKind;
   let text='';
   if(assets.every(Boolean)){
    const required=assets.filter(item=>!item.direct&&!item.quickPreview);
    const failed=required.filter(item=>item.storage==='failed').length;
    const pending=required.filter(item=>['queued','working'].includes(item.storage)).length;
    const ready=assets.length-pending-failed;
    const publish=canPublish()?'发布':'提交审核';
    if(failed)text=`${failed} 个课件转换失败，请到资源库重试转换或替换课件。`;
    else if(pending){
     const running=required.some(item=>item.storage==='working');
     text=`课件${running?'转换中':'等待转换'}（${ready}/${assets.length} 已就绪）`;
     if(type==='editor')text+=`。可先保存草稿，转换完成后再${publish}。`;
    }else if(type==='saved'||(type==='draft'&&assets.some(item=>item.direct||item.quickPreview||item.storage==='ready'))){
     text=`课件已就绪，可以继续编辑并${publish}。`;
    }
   }
   if(node.textContent!==text)node.textContent=text;
  });
 }

 let refreshLibraryPage;
 function libraryFile(id){return libraryItems.find(item=>item.id===id);}
 function categoryManager(){
  const rows=libraryCategories.map(item=>`<div class="row">
   <div class="grow"><b>${esc(item.name)}</b></div>
   <div class="actions">${btn('改名','library-category-rename','edit',false,`data-id="${esc(item.id)}" data-name="${esc(item.name)}"`)}
    ${btn('删除','library-category-delete','trash',false,`data-id="${esc(item.id)}" data-name="${esc(item.name)}" data-danger`)}</div>
  </div>`).join('');
  modal('管理分类',(rows||empty('还没有分类。'))+
   platformForm('library-category',hiddenValue('action','create')+fieldText('name','新分类','',20),'添加分类'));
 }
 let libraryPreview=null;
 function drawLibraryPreview(){
  const view=libraryPreview;
  if(!view)return;
  const last=Math.max(0,view.slides.length-1);
  view.page=Math.min(Math.max(0,view.page),last);
  const lines=(view.slides[view.page]||[]).map(line=>`<p>${esc(line)}</p>`).join('')||'<p class="footnote">这一页没有可提取的文字。</p>';
  const pictures=Array.from({length:view.pptImages?.[view.page]||0},(_,index)=>
   `<img class="library-preview-page" alt="" src="/api/slide-image/${encodeURIComponent(view.id)}/${view.page}/${index}">`).join('');
  const ready=view.storage==='ready'
   ?`<img class="library-preview-page" alt="第 ${view.page+1} 页" src="/api/stream/${encodeURIComponent(view.id)}/page-${view.page+1}.jpg">`:'';
  const frame=ready||pictures;
  modal(view.filename,`<div class="library-preview"><div class="library-preview-stage">${frame||`<div class="library-preview-text">${lines}</div>`}</div>
   <div class="actions">${btn('上一页','library-preview-step','left',false,`data-step="-1" ${view.page?'':'disabled'}`)}
    <span class="meta">${view.page+1} / ${view.slides.length}</span>
    ${btn('下一页','library-preview-step','chevr',false,`data-step="1" ${view.page<last?'':'disabled'}`)}</div></div>`);
 }
 async function previewLibrary(id){
  const item=libraryFile(id);
  if(!item)return;
  if(String(item.mime||'').startsWith('video/')){
   if(!item.direct&&item.storage!=='ready'){
    modal(item.filename,`<p class="footnote">${esc(resourceProgressLabel(item))}。完成后再预览。</p>`);
    return;
   }
   const id=encodeURIComponent(item.id);
   const src=item.direct?`/api/media/${id}`:`/api/stream/${id}/standard.mp4`;
   modal(item.filename,`<video class="library-preview-video" src="${src}" controls playsinline preload="metadata"></video>
    <p class="footnote">${esc(resourceProgressLabel(item))}</p>`);
   return;
  }
  try{
   const data=await requestJson('/api/resource?id='+encodeURIComponent(id));
   if(data.kind==='slides'&&data.slides?.length){
    libraryPreview={id,filename:item.filename,storage:item.storage,slides:data.slides,pptImages:data.pptImages||[],page:0};
    drawLibraryPreview();
    return;
   }
  }catch{/* 未转换的课件只显示状态。 */}
  modal(item.filename,`<p class="footnote">${esc(resourceProgressLabel(item))}</p>`);
 }
 function watchResourceConversions(target, library) {
  const controller=new AbortController();
  let timer, libraryRows, lastPage;
  const draw=()=>{
   if(!libraryRows)return;
   const rows=filteredLibrary(libraryRows);
   const page=sliceList('library',rows,8,'个');
   const signature=JSON.stringify([libraryCanManage,libraryCategories]);
   const tools=target.querySelector('.library-filters');
   if(!tools||target.dataset.tools!==signature){
    const typing=tools&&target.contains(document.activeElement);
    if(!typing){
     target.innerHTML=libraryTools()+'<div class="library-table"></div>';
     target.dataset.tools=signature;
     mountDropdowns(target.querySelector('.library-filters'));
    }
   }
   const slot=target.querySelector('.library-table');
   const fingerprint=JSON.stringify([libraryQuery,page,libraryCategories]);
   if(slot&&fingerprint!==lastPage){
    const pager=page.footer||(rows.length?`<nav class="list-pagination" aria-label="列表分页"><span class="list-page-summary">共 ${rows.length} 个</span></nav>`:'');
    const start=((listPages.get('library')||1)-1)*8;
    if (!slot.querySelector('.dropdown-popup:popover-open')) {
     slot.innerHTML=libraryConversionNote(libraryRows)+resourceTable(page.items,start)+pager;
     mountDropdowns(slot);
     lastPage=fingerprint;
    }
   }
   restorePageFocus('library');
  };
  if(library)refreshLibraryPage=draw;
  async function refresh() {
   if(controller.signal.aborted||!target.isConnected)return;
   try{
    const rows=await requestJson('/api/library',{signal:controller.signal});
    if(controller.signal.aborted||!target.isConnected)return;
    if(library){
     let catalog={categories:libraryCategories,canManage:libraryCanManage};
     try{catalog=await requestJson('/api/library-categories',{signal:controller.signal});}catch{/* 分类接口失败时仍显示文件。 */}
     if(controller.signal.aborted||!target.isConnected)return;
     libraryItems=rows;
     libraryRows=rows;
     libraryCategories=catalog.categories||[];
     libraryCanManage=!!catalog.canManage;
     draw();
    }else updateConversionSummaries(rows);
   }catch(error){
    if(library&&libraryRows===undefined&&!controller.signal.aborted)target.textContent=error.message;
   }finally{
    if(!controller.signal.aborted&&target.isConnected)timer=setTimeout(refresh,4000);
   }
  }
  cleanup=()=>{controller.abort();clearTimeout(timer);if(library)refreshLibraryPage=undefined;};
  refresh();
 }

 function loadPlatformView(){
  const target=document.querySelector('[data-platform-load]');
  if(!target){
   const progress=document.querySelector('[data-conversion-assets], [data-conversion-asset]');
   if(progress)watchResourceConversions(progress,false);
   return;
  }
  const section=target.dataset.platformLoad;
  if(section==='library'){watchResourceConversions(target,true);return;}
  if(section==='audit'){loadAuditPage(target);return;}
  requestJson('/api/'+section).then(rows=>{
   if(target.isConnected)target.innerHTML=rewardsTable(rows,target.dataset.manage==='1');
  }).catch(err=>{if(target.isConnected)target.textContent=err.message;});
 }

 async function resourceLibraryDialog(replaceIndex){
  const page=location.hash;
  const adding=replaceIndex===undefined||replaceIndex==='';
  const items=await requestJson('/api/library');
  if(page!==location.hash||!editDraft)return;
  if(!adding&&!editDraft.chapters[replaceIndex])return;
  const choices=items.filter(it=>it.attachable&&it.storage!=='failed');
  const waiting=choices.filter(it=>['queued','working'].includes(it.storage)).length;
  const rows=choices.map(it=>`<label class="library-pick">
    <input type="${adding?'checkbox':'radio'}" name="library-pick" value="${esc(it.id)}">
    <span class="grow"><b>${esc(it.filename)}</b><p>${esc(resourceProgressLabel(it))}${it.courses.length?` · 已被 ${it.courses.length} 门课程引用`:''}</p></span>
   </label>`).join('');
  const note=waiting?`<p class="footnote">有 ${waiting} 个课件还在转换或排队。可以先选上，转换完成前依赖原版式的课程不能发布。</p>`:'';
  const emptyState=empty('资源库还没有可用课件。请先到资源库批量上传。',platformEnabled()?linkBtn('打开资源库',href('resources'),'folder'):'');
  const confirm=btn('确认','resource-attach-confirm','',true,adding?'':`data-index="${replaceIndex}"`);
  modal(adding?'从资源库添加章节':'替换章节资源',
   (rows?`${note}<div class="library-pick-list">${rows}</div>`:emptyState)+
   `<div class="actions library-pick-actions">${btn('取消','close')}${rows?confirm:''}</div>`);
 }

 async function discussionDialog(id){
  const page=location.hash;
  const data=await requestJson('/api/discussions?course='+encodeURIComponent(id));
  if(page!==location.hash)return;
  const pending={pending:'待审核',approved:'已公开',hidden:'已隐藏'};
  const entries=data.items.map(item=>`<div class="discussion-entry">
   <div class="labelrow"><strong>${esc(item.name)} ${item.rating?' · '+item.rating+' 星':''}</strong>
    ${data.moderator||item.mine?chip(pending[item.state]):`<small>${esc(item.created)}</small>`}</div>
   <p class="plain-text">${esc(item.text)}</p>
   ${item.reply?`<p class="plain-text meta">回复　${esc(item.reply)}</p>`:''}
   ${data.moderator?btn('审核与回复','discussion-moderate','check',false,`data-id="${item.id}" data-course="${esc(id)}" data-reply="${esc(item.reply)}"`):''}
  </div>`).join('');
  const courseId=hiddenValue('course',id);
  const question=data.discussionEnabled?platformForm('discussion',courseId+fieldArea('text','发表问答'),'提交审核'):'';
  const rating=data.ratingEnabled?platformForm('discussion',courseId+
   `<label class="field">课程评价<select name="rating">${[5,4,3,2,1].map(n=>opt(n,5,n+' 星')).join('')}</select></label>`+
   fieldArea('text','评价内容','',800,false),'提交评价'):'';
  const published=data.items.filter(i=>i.state==='approved'&&i.rating);
  const ratingSummary=published.length?`<p class="meta">评分 ${(published.reduce((sum,i)=>sum+i.rating,0)/published.length).toFixed(1)} / 5 · ${published.length} 人评价</p>`:'';
  modal('课程问答与评价',ratingSummary+(entries||empty('暂无讨论。'))+
   ((visible(course(id))&&(question||rating))?`<div class="discussion-forms">${question}${rating}</div>`:''));
 }

 function quizQuestion(number,item){
  const opts=item?.options??['','','',''];
  const kind=item?.type||'single';
  return `<section class="quiz-question" data-kind="${kind}">
   <div class="quiz-question-head"><h3>第 ${number} 题</h3>${action('移除此题','quiz-remove-question')}</div>
   <label class="field">题型<select data-question-type>${[['single','单选'],['multiple','多选'],['boolean','判断']].map(([v,l])=>opt(v,kind,l)).join('')}</select></label>
   ${fieldText('prompt','题干',item?.prompt,500)}
   <p class="footnote">勾选左侧，标出正确答案。判断题只显示前两项，依次是正确和错误。</p>
   <div class="quiz-options">${Array.from({length:Math.max(4,opts.length)},(_,i)=>`<label class="quiz-option"><input type="checkbox" data-answer aria-label="第 ${i+1} 个选项为正确答案" ${item?.answers?.includes(i)?'checked':''}><input data-option maxlength="150" aria-label="选项 ${i+1}" placeholder="选项 ${i+1}" value="${esc(opts[i]||'')}"></label>`).join('')}</div>
  </section>`;
 }
 function tuneQuizQuestion(row){
  const kind=row.querySelector('[data-question-type]').value;
  row.dataset.kind=kind;
  if(kind==='multiple')return;
  const visible=[...row.querySelectorAll('.quiz-option')].filter((_,i)=>kind!=='boolean'||i<2);
  visible.map(option=>option.querySelector('[data-answer]')).filter(box=>box.checked).slice(1).forEach(box=>{box.checked=false});
  if(kind==='boolean')[...row.querySelectorAll('.quiz-option')].slice(2).forEach(option=>{option.querySelector('[data-answer]').checked=false});
 }
 async function quizDialog(id,edit){
  const page=location.hash;
  const quiz=await requestJson('/api/quiz?course='+encodeURIComponent(id)+(edit?'&edit=1':''));
  if(page!==location.hash)return;
  const fields=hiddenValue('course',id)+hiddenValue('revision',quiz.revision||0);
  if(edit){
   modal('配置课程测验',platformForm('quiz',fields+uiCheck('enabled','启用测验',{checked:quiz.enabled})+
    uiCheck('issueCertificate','通过测验后颁发结业证书',{checked:quiz.issueCertificate})+
    '<p class="footnote">启用后，新通过测验的学员将获得证书，每人每门课程最多一张。</p>'+
    `<div class="formgrid">
     <label class="field">及格分<input type="number" name="passing" min="1" max="100" value="${quiz.passing||60}"></label>
     <label class="field">最大提交次数<input type="number" name="maxAttempts" min="1" max="50" value="${quiz.maxAttempts||3}"></label>
    </div>`+
    `<div id="quiz-questions">${(quiz.questions||[]).map((q,i)=>quizQuestion(i+1,q)).join('')}</div>`+
    btn('添加题目','quiz-add-question','plus'),'保存测验'));
   return;
  }
  if(!quiz.enabled){modal('课程测验',empty('当前课程暂无测验。'));return;}
  const certificate=quiz.earnedCertificate
   ?uiBanner('已获得结业证书 · 可在我的学习中查看',{tone:'success'})
   :quiz.issueCertificate?uiBanner('完成课程并通过测验后可获得结业证书。'):'';
  const previous=quiz.history.length?table(['日期','成绩','结果'],quiz.history.map(r=>`<tr><td>${esc(r.created)}</td><td>${r.score}</td><td>${r.passed?'已通过':'未通过'}</td></tr>`).join('')):'';
  const eligible=quiz.eligible&&!quiz.history.some(n=>n.passed)&&quiz.history.length<quiz.maxAttempts;
  const message=quiz.history.some(n=>n.passed)?'已通过测验。':quiz.history.length>=quiz.maxAttempts?'提交次数已用完。':'请先完成课程全部章节。';
  const questions=quiz.questions.map((q,i)=>`<fieldset class="permission-options quiz-answer"><legend>${i+1}. ${esc(q.prompt)}</legend>
   ${q.options.map((option,j)=>`<label class="check"><input type="${q.type==='multiple'?'checkbox':'radio'}" name="answer-${i}" value="${j}">${esc(option)}</label>`).join('')}</fieldset>`).join('');
  modal('课程测验',`<p class="meta">及格分 ${quiz.passing} · 已提交 ${quiz.history.length} / ${quiz.maxAttempts} 次</p>${certificate}${previous}`+
   (eligible?platformForm('take-quiz',fields+hiddenValue('attempt',uid())+questions,'提交答卷'):`<p class="footnote">${message}</p>`));
 }

 function parsePlatformForm(form){
  const data=Object.fromEntries(new FormData(form)),op=form.dataset.operation;
  for(const key of ['revision','rating','passing','maxAttempts','cost','stock']){
   if(key in data)data[key]=Number(data[key]);
  }
  if(data.remove)data.remove=true;
  if(['announcement','live','reward'].includes(op))data.published=Boolean(data.published);
  if(op==='announcement')data.pinned=Boolean(data.pinned);
  if(op==='course-trash-settings')data.days=Number(data.days);
  if(op==='dingtalk-config')data.enabled=Boolean(data.enabled);
  if(op==='site-settings'){
   data.threshold=Number(data.threshold);
   data.dwell=Number(data.dwell);
   data.courseTrashRetentionDays=Number(data.courseTrashRetentionDays);
   data.reminderDays=String(data.reminderDays||'').split(/[,，\s]+/).filter(Boolean).map(Number);
  }
  if(op==='path'){
   data.published=Boolean(data.published);
   data.remove=Boolean(data.remove);
   data.courseIds=[...form.querySelectorAll('input[name=courseIds]:checked')].map(input=>input.value);
  }
  if(op==='moderation')data.id=Number(data.id);
  if(op==='quiz'){
   data.enabled=Boolean(data.enabled);
   data.issueCertificate=Boolean(data.issueCertificate);
   data.questions=[...form.querySelectorAll('.quiz-question')].map(row=>{
    const kind=row.querySelector('[data-question-type]').value;
    const options=[],answers=[];
    [...row.querySelectorAll('.quiz-option')].forEach((option,i)=>{
     const label=kind==='boolean'?['正确','错误'][i]:option.querySelector('[data-option]').value.trim();
     if(!label)return;
     if(option.querySelector('[data-answer]').checked)answers.push(options.length);
     options.push(label);
    });
    return {type:kind,prompt:row.querySelector('[name=prompt]').value,options,answers};
   });
  }
  if(op==='take-quiz')data.answers=[...form.querySelectorAll('.quiz-answer')].map(q=>[...q.querySelectorAll('input:checked')].map(input=>Number(input.value)));
  if(op==='delete-assets')data.ids=[...form.querySelectorAll('input[name=ids]')].map(input=>input.value);
  return data;
 }
 
 if(platformEnabled()){
  document.addEventListener('click',async e=>{
   const button=e.target.closest('[data-act]');
   if(!button)return;
   const {act,id,kind,name,index,course:courseId,reply}=button.dataset;
   try{
    switch(act){
     case 'catalog-add': editCatalog(kind,'','create'); break;
     case 'catalog-rename': editCatalog(kind,name,'rename'); break;
     case 'catalog-delete': await editCatalog(kind,name,'delete'); break;
     case 'bulletin-new': bulletinDialog(); break;
     case 'bulletin-edit': case 'bulletin-remove':
      bulletinDialog(S.announcements.find(x=>x.id===id),act==='bulletin-remove'); break;
     case 'bulletin-view': {
      const item=S.announcements.find(x=>x.id===id);
      modal(item.title,`<p class="plain-text">${esc(item.content)}</p><p class="meta">${esc(item.updated)}</p>`);break;
     }
     case 'live-new':liveDialog();break;
     case 'live-edit':case 'live-remove':liveDialog(S.managedLive.find(x=>x.id===id),act==='live-remove');break;
     case 'reward-new':rewardDialog();break;
     case 'reward-edit':case 'reward-remove':rewardDialog(rewardItems.find(x=>x.id===id),act==='reward-remove');break;
     case 'reward-redeem':{
      const item=rewardItems.find(x=>x.id===id);
      modal('确认兑换',platformForm('redeem',hiddenValue('id',uid())+hiddenValue('reward',id)+hiddenValue('revision',item.revision)+
       `<p>消耗 ${item.cost} 积分兑换「${esc(item.title)}」。</p>`,'确认兑换'));
      break;
     }
     case 'order-fulfill':modal('确认发放',platformForm('fulfill',hiddenValue('id',id)+'<p>确认已向学员发放兑换商品？</p>','确认发放'));break;
     case 'library-add':
      if(uploading){toast('请等待资源准备完成');return;}
      await resourceLibraryDialog(); break;
     case 'library-upload-dismiss': showLibraryUpload(null); break;
     case 'library-picker': await resourceLibraryDialog(index); break;
     case 'library-upload-pick':
      if(uploading){toast('请等待资源准备完成');return;}
      document.getElementById('library-upload')?.click(); break;
     case 'resource-attach-confirm': {
      const draft=editDraft;
      const picked=[...document.querySelectorAll('dialog input[name="library-pick"]:checked')].map(input=>input.value);
      if(!picked.length){toast(index===undefined||index===''?'请先选择课件':'请选择一个课件');return;}
      if(button.dataset.busy)return;
      button.dataset.busy='1';
      const loaded=[];
      try{
       for(const assetId of picked)loaded.push(await requestJson('/api/resource?id='+encodeURIComponent(assetId)));
      }catch(error){delete button.dataset.busy;toast(error.message);return;}
      if(!draft||draft!==editDraft)return;
      const adding=index===undefined||index==='';
      if(adding){
       for(const item of loaded){
        const title=(item.filename||'').replace(/\.[^.]+$/,'').slice(0,100)||'未命名章节';
        draft.chapters.push({...item,id:uid(),title});
       }
       closeModal();render();toast(loaded.length>1?`已添加 ${loaded.length} 个章节`:'已从资源库添加章节');
      }else{
       const at=Number(index),old=draft.chapters[at];
       if(!old)return;
       draft.chapters[at]={...loaded[0],id:uid(),title:old.title};
       closeModal();render();toast('章节资源已替换');
      }
      break;
     }
     case 'delete-resource':
      modal('删除资源',platformForm('delete-asset',hiddenValue('id',id)+
       confirmationImpact(name||'资源','删除后无法恢复。仅未被任何课程（含草稿与回收站）引用的资源可删除。'),'确认删除',true));
      break;
     case 'library-download': {
      const item=libraryFile(id);
      if(!item)return;
      try{
       const response=await fetch('/api/media/'+encodeURIComponent(id)+'?download=1');
       if(!response.ok)throw Error();
       deliver(await response.blob(), item.filename);
      }catch{toast('无法下载该文件');}
      break;
     }
     case 'library-preview': await previewLibrary(id); break;
     case 'library-preview-step':
      if(!libraryPreview)return;
      libraryPreview.page+=Number(button.dataset.step)||0;
      drawLibraryPreview();
      break;
     case 'library-rename': {
      const item=libraryFile(id);
      if(!item)return;
      modal('重命名',platformForm('library-rename',hiddenValue('id',id)+
       fieldText('filename','文件名',item.filename.replace(/\.[^.]+$/,''),180)+
       '<p class="footnote">扩展名会自动保留。</p>','保存'));
      break;
     }
     case 'library-categorize': {
      const item=libraryFile(id);
      if(!item)return;
      const choices=`<option value="">未分类</option>${libraryCategories.map(category=>opt(category.id,item.category||'',category.name)).join('')}`;
      modal('设置分类',platformForm('library-categorize',hiddenValue('id',id)+
       `<label class="field">分类<select name="category">${choices}</select></label>`+
       (libraryCanManage?'':'<p class="footnote">分类由全公司培训管理员维护，这里只能选用已有分类。</p>'),'保存'));
      break;
     }
     case 'library-categories': categoryManager(); break;
     case 'library-category-rename':
      modal('重命名分类',platformForm('library-category',hiddenValue('action','rename')+hiddenValue('id',id)+
       fieldText('name','分类名称',name,20),'保存'));
      break;
     case 'library-category-delete':
      modal('删除分类',platformForm('library-category',hiddenValue('action','delete')+hiddenValue('id',id)+
       confirmationImpact(name||'分类','分类删除后，其中的文件会变为未分类。文件本身不会删除。'),'确认删除',true));
      break;
     case 'caption-pick': document.getElementById('caption-upload').dataset.index=index;document.getElementById('caption-upload').click();break;
     case 'caption-remove': delete editDraft.chapters[Number(index)].captions;render();break;
     case 'queue-resource':
      if(button.dataset.requeue){
       modal('重新排队',`<p>「${esc(name||'这个文件')}」当前这一步会先做完，然后从头再转换一次。正在正常转换时不需要点。</p><div class="actions">${btn('取消','close')}${btn('重新排队','queue-resource','',true,`data-id="${esc(id)}"`)}</div>`);
       break;
      }
      {const queued=await post('queue-asset',{id});render();toast(queued.deferred?'当前步骤结束后会重新排队':'已加入转换队列');}
      break;
     case 'discussion-open':await discussionDialog(id);break;
     case 'discussion-moderate':
      modal('审核与回复',platformForm('moderation',hiddenValue('id',id)+hiddenValue('course',courseId)+
       `<label class="field">审核结果<select name="state">${opt('approved','approved','公开')}${opt('hidden','','隐藏')}</select></label>`+
       fieldArea('reply','回复',reply,800,false),'保存审核结果'));break;
     case 'reject-course':modal('退回课程',platformForm('reject-course',hiddenValue('id',id)+
      hiddenValue('revision',course(id).revision)+fieldArea('reason','退回原因','',500),'确认退回'));break;
     case 'quiz-open':await quizDialog(id,false);break;
     case 'quiz-edit':await quizDialog(id,true);break;
     case 'path-edit':pathDialog((S.managedPaths||[]).find(p=>p.id===id));break;
     case 'path-publish':{
      const item=(S.managedPaths||[]).find(p=>p.id===id);
      if(!item)break;
      await post('path',{id:item.id,revision:item.revision,title:item.title,intro:item.intro||'',
       audience:item.audience,courseIds:item.courseIds||[],published:!item.published});
      await updateServerView();
      toast(item.published?'已取消发布':'路径已发布');
      break;
     }
     case 'path-remove':pathDialog((S.managedPaths||[]).find(p=>p.id===id),true);break;
     case 'dingtalk-copy':{
      const input=document.getElementById('dingtalk-callback');
      const value=input?.value||'';
      if(!value)break;
      try{await navigator.clipboard.writeText(value);}
      catch{input.focus();input.select();document.execCommand('copy');}
      toast('地址已复制');
      break;
     }
     case 'dingtalk-test':{
      const result=await post('dingtalk-test',{});
      toast(result.message||'已连上钉钉');
      break;
     }
     case 'dingtalk-departments':{
      rememberDingtalkForm();
      const result=await post('dingtalk-departments',{});
      dingtalkRemote=result.departments||[];
      render();
      toast(dingtalkRemote.length?`读到 ${dingtalkRemote.length} 个部门`:'没有读到部门');
      break;
     }
     case 'dingtalk-manual':{
      const box=document.getElementById('dingtalk-manual');
      if(!box)break;
      box.hidden=!box.hidden;
      button.textContent=box.hidden?'手动填写编号':'收起手动填写';
      if(!box.hidden)mountDropdowns(box);
      break;
     }
     case 'dingtalk-map-add':{
      const list=document.getElementById('dingtalk-map-list');
      if(!list)break;
      list.insertAdjacentHTML('beforeend',`<div class="formgrid dingtalk-map-row">
        <label class="field">钉钉部门编号<input data-ding-id maxlength="64" value=""></label>
        <label class="field">对应到<select data-ding-dept>${depts.map(d=>opt(d,depts[0])).join('')}</select></label>
        ${action('移除','dingtalk-map-remove')}
       </div>`);
      mountDropdowns(list);
      break;
     }
     case 'dingtalk-map-remove':button.closest('.dingtalk-map-row')?.remove();break;
     case 'dingtalk-map-save':{
      const seen=new Set();
      const items=[];
      for(const row of document.querySelectorAll('.dingtalk-dept-row, .dingtalk-map-row')){
       if(row.closest('#dingtalk-manual')?.hidden)continue;
       const ding_dept_id=row.dataset.dingId||row.querySelector('[data-ding-id]')?.value.trim()||'';
       const dept_name=row.querySelector('[data-ding-dept]')?.value||'';
       if(!ding_dept_id||!dept_name||seen.has(ding_dept_id))continue;
       seen.add(ding_dept_id);
       items.push({ding_dept_id,dept_name});
      }
      await post('dingtalk-dept-map',{items});
      toast('部门对应已保存');
      break;
     }
     case 'quiz-add-question':{
      const list=document.getElementById('quiz-questions');
      if(list.children.length<50)list.insertAdjacentHTML('beforeend',quizQuestion(list.children.length+1));
      mountDropdowns(list);
      break;
     }
     case 'quiz-remove-question': {
      e.preventDefault();
      button.closest('.quiz-question').remove();
      document.querySelectorAll('.quiz-question h3').forEach((node,i)=>node.textContent='第 '+(i+1)+' 题');
      break;
     }
     default: return;
    }
   }catch(err){toast(err.message);}
  });

  const applyLibrarySearch=target=>{
   if(!target?.closest?.('.library-filters')||target.name!=='q')return;
   libraryQuery.q=target.value;
   listPages.set('library',1);
   refreshLibraryPage?.();
  };
  document.addEventListener('input',e=>{
   if(e.isComposing)return;
   applyLibrarySearch(e.target);
  });
  document.addEventListener('compositionend',e=>applyLibrarySearch(e.target));
  document.addEventListener('change',e=>{
   const type=e.target.closest?.('[data-question-type]');
   if(type){tuneQuizQuestion(type.closest('.quiz-question'));return;}
   const answer=e.target.closest?.('.quiz-question [data-answer]');
   if(!answer?.checked)return;
   const row=answer.closest('.quiz-question');
   if(row.dataset.kind==='multiple')return;
   row.querySelectorAll('[data-answer]').forEach(box=>{if(box!==answer)box.checked=false;});
  });
  document.addEventListener('change',async e=>{
   if(e.target.classList.contains('library-head-filter')){
    libraryQuery[e.target.name]=e.target.value;
    listPages.set('library',1);
    refreshLibraryPage?.();
    return;
   }
   if(e.target.id!=='caption-upload')return;
   const input=e.target, file=input.files[0], ch=editDraft?.chapters[Number(input.dataset.index)];
   if(!file||!ch)return;
   try{
    ch.captions=(await requestJson('/api/upload',{method:'POST',headers:{'X-File-Name':encodeURIComponent(file.name)},body:file})).id;
    render();toast('字幕已添加');
   }catch(err){toast(err.message);}finally{input.value='';}
  });

  document.addEventListener('submit',async e=>{
   const form=e.target,op=form.dataset.operation;
   if(!op)return;
   e.preventDefault();e.stopImmediatePropagation();
   const button=form.querySelector('button:not([type])');
   if(button.disabled)return;
   const error=form.querySelector('.error');
   error.hidden=true;button.disabled=true;
   try{
    const data=parsePlatformForm(form),result=await post(op,data);
    if(op==='dingtalk-config')dingtalkSecretDraft='';
    await updateServerView();
    if(op==='take-quiz'){
     toast('测验得分 '+result.score+' 分 · '+(result.passed?'已通过':'未通过'));
     await quizDialog(data.course,false);
    }else if(op==='moderation'){
     toast('审核结果已保存');await discussionDialog(data.course);
    }    else if(op==='delete-asset'){closeModal();toast('资源已删除');}
    else if(op==='library-category'||op==='library-rename'||op==='library-categorize'){
     closeModal();toast('已保存');
    }
    else toast(op==='dingtalk-config'?'已保存。接下来把地址贴到钉钉。':op==='discussion'?'已提交审核':'已保存');
    if(op==='reject-course'){editDraft=null;editorKey='';render();}
   }catch(err){error.textContent=err.message;error.hidden=false;}
   finally{button.disabled=false;}
  },true);
 }

 function liveView(){
  const slots=(S.liveSessions||[]).slice().sort((a,b)=>a.starts.localeCompare(b.starts));
  return cardHead('直播活动','查看培训安排，打开主办方的直播入口。')+
   (slots.length?slots.map(item=>panel(esc(item.title),`<p class="meta">${esc(item.presenter)} · ${esc(item.starts.replace('T',' '))} – ${esc(item.ends.replace('T',' '))}（北京时间）</p>
    <p class="plain-text">${esc(item.intro)}</p><a class="btn primary" href="${esc(item.joinUrl)}" target="_blank" rel="noopener noreferrer">${ic('play')}打开直播</a>`)).join(''):empty('暂无直播安排。'));
 }
 function liveManagement(){
  return panel('直播场次',(S.managedLive||[]).length?
   table(['活动','开始时间','受众','状态','操作'],S.managedLive.map(item=>`<tr>
    <td>${esc(item.title)}</td><td>${esc(item.starts.replace('T',' '))}</td>
    <td>${esc(item.audience)}</td><td>${chip(item.published?'已发布':'草稿')}</td>
    <td><div class="actions">${btn('编辑','live-edit','edit',false,`data-id="${esc(item.id)}"`)}
    ${action('删除','live-remove',`data-id="${esc(item.id)}"`)}</div></td></tr>`).join('')):empty('暂无场次。'));
 }
 function liveDialog(item,remove){
  modal(remove?'删除直播':item?'编辑直播':'新建直播',platformForm('live',identity(item)+
   (remove?hiddenValue('remove','1')+`<p>确认删除「${esc(item.title)}」？</p>`:
    fieldText('title','活动名称',item?.title)+fieldText('presenter','主讲人',item?.presenter,60)+
    fieldArea('intro','活动说明',item?.intro,600,false)+audienceField(item?.audience)+
    `<div class="formgrid">${['starts','ends'].map((key,i)=>`<label class="field">${i?'结束':'开始'}时间（北京时间）<input name="${key}" type="datetime-local" value="${esc(item?.[key])}" required></label>`).join('')}</div>
     <label class="field">直播链接<input type="url" name="joinUrl" value="${esc(item?.joinUrl)}" required maxlength="1000" placeholder="https://"></label>`+
    checkbox('published','发布并通知受众',item?.published)),remove?'确认删除':'保存直播'));
 }
 function rewardsView(){
  return cardHead('积分兑换','课程完成后可获得积分，用于兑换商品。')+panel('积分商城','<div data-platform-load="rewards" aria-live="polite">正在加载…</div>');
 }
 let rewardItems=[];
 function rewardsTable(data,admin){
  rewardItems=data.items;
  const rows=data.items.filter(i=>admin||i.published).map(i=>`<tr>
   <td><strong>${esc(i.title)}</strong><p class="meta">${esc(i.intro)}</p></td><td>${i.cost} 分</td><td>${i.stock}</td>
   <td>${admin?`<div class="actions">${chip(i.published?'已上架':'草稿')}${btn('编辑','reward-edit','edit',false,`data-id="${esc(i.id)}"`)}
       ${action('删除','reward-remove',`data-id="${esc(i.id)}"`)}</div>`:
    btn('兑换','reward-redeem','check',false,`data-id="${esc(i.id)}" ${i.cost>data.balance||i.stock<1?'disabled':''}`)}</td></tr>`).join('');
  const list=rows?table(['商品','积分价格','库存','操作'],rows):empty('暂无兑换商品。');
  const orders=data.orders.filter(r=>admin||r.person===connected.user.id).map(r=>`<tr>
   <td>${esc(r.title)}</td><td>${esc(r.name)}</td><td>${r.cost}</td><td>${esc(r.date)}</td><td>${r.state==='fulfilled'?chip('已发放','success'):
    admin?btn('确认发放','order-fulfill','check',false,`data-id="${esc(r.id)}"`):chip('待发放','amber')}</td></tr>`).join('');
  const ledger=admin?'':`<h2>积分明细</h2>${data.history.length?table(['日期','摘要','变动'],data.history.map(r=>`<tr>
   <td>${esc(r.created)}</td><td>${esc(r.title)}</td><td>${r.amount>0?'+':''}${r.amount}</td></tr>`).join('')):empty('暂无积分记录。')}`;
  return (admin?'':`<p>可用积分 <strong>${data.balance}</strong></p>`)+list+
   `<div class="platform-section"><h2>${admin?'兑换订单':'我的兑换'}</h2>${orders?table(['商品','领取人','积分','日期','状态'],orders):empty('暂无兑换记录。')}</div>`+
   ledger;
 }
 function rewardDialog(item,remove){
  modal(remove?'删除商品':item?'编辑商品':'新增商品',platformForm('reward',identity(item)+
   (remove?hiddenValue('remove','1')+`<p>确认删除「${esc(item.title)}」？</p>`:
    fieldText('title','商品名称',item?.title)+fieldArea('intro','兑换说明',item?.intro,600,false)+
    `<div class="formgrid"><label class="field">积分价格<input type="number" name="cost" min="1" max="100000" required value="${item?.cost??10}"></label>
    <label class="field">库存<input type="number" name="stock" min="0" max="100000" required value="${item?.stock??0}"></label></div>`+
    checkbox('published','上架商品',item?.published)),remove?'确认删除':'保存商品'));
 }
