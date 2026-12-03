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
 const platformForm=(op,fields,label='保存',danger=false)=>`<form class="platform-form" data-operation="${op}">
  ${fields}<p class="error" role="alert" hidden></p>
  <div class="actions account-form-actions">${btn('取消','close')}<button class="btn ${danger?'danger':'primary'}">${label}</button></div></form>`;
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
  const rows=page.items.map(item=>`<tr><td><strong>${esc(item.title)}</strong></td>
   <td>${esc(item.audience)}</td><td>${chip(item.published?'已发布':'草稿',item.published?'success':'neutral')} ${item.pinned?chip('置顶'):''}</td>
   <td>${esc(item.updated)}</td><td>${rowActions(item.title,`
   ${btn('编辑','bulletin-edit','edit',false,`data-id="${esc(item.id)}"`)}
   ${btn('删除','bulletin-remove','trash',false,`data-id="${esc(item.id)}" data-danger`)}
   `)}</td></tr>`).join('');
  return cardHead('运营管理','向学员发布公告。',btn('新建公告','bulletin-new','plus',true))+
   panel('公告',rows?table(['标题','受众','状态','更新时间','操作'],rows)+page.footer:empty('暂无公告。'));
 }

 function auditLogView(){
  return cardHead('操作日志','查看账号、课程和设置的变更记录。')+
   panel('操作记录','<div data-platform-load="audit" aria-live="polite">正在加载…</div>');
 }

 function siteSettingsView(){
  const s=S.siteSettings||{};
  const map=S.dingtalkDeptMap||[];
  const reminder=(s.reminderDays||[3,1]).join(',');
  const fields=hiddenValue('revision',s.revision||1)+
   `<div class="formgrid">
     <label class="field">视频完成阈值（%）<input type="number" name="threshold" min="50" max="100" value="${esc(s.threshold??90)}" required></label>
     <label class="field">课件每页停留（秒）<input type="number" name="dwell" min="1" max="120" value="${esc(s.dwell??2)}" required></label>
    </div>
    <label class="field">任务催办提前天数（逗号分隔）<input name="reminderDays" value="${esc(reminder)}" placeholder="3,1" required></label>
    <label class="field">课程回收站保留天数<select name="courseTrashRetentionDays">${[0,7,30,90].map(d=>opt(d,s.courseTrashRetentionDays||0,d?d+' 天':'关闭自动清理')).join('')}</select></label>`;
  const mapRows=map.map((item,i)=>`<div class="formgrid dingtalk-map-row" data-map-index="${i}">
    <label class="field">钉钉部门 ID<input data-ding-id maxlength="64" value="${esc(item.ding_dept_id)}"></label>
    <label class="field">映射到部门<select data-ding-dept>${depts.map(d=>opt(d,item.dept_name)).join('')}</select></label>
    ${action('移除','dingtalk-map-remove')}
   </div>`).join('');
  return cardHead('全站设置','学习规则对全部课程生效。登录页文案和钉钉部门也在这里配置。')+
   panel('学习规则',platformForm('site-settings',fields,'保存全站设置'))+
   (S.loginCopy?loginCopyView():'')+
   (isSuperAdmin()?panel('钉钉部门映射',
    `<p class="footnote">未映射的钉钉部门无法登录。可先在部门管理中维护。</p>
     <div id="dingtalk-map-list">${mapRows||'<p class="footnote">暂无映射。</p>'}</div>
     <div class="actions">${btn('添加映射','dingtalk-map-add','plus')}${btn('保存映射','dingtalk-map-save','save',true)}</div>`):'');
 }

 function pathsView(section){
  const manage=Array.isArray(S.managedPaths);
  const items=manage?S.managedPaths:(S.paths||[]);
  if(section&&section!=='list'){
   const item=items.find(p=>p.id===section);
   if(!item)return empty('学习路径不存在。',linkBtn('返回路径列表',href('paths')));
   const courses=(item.courseIds||[]).map(id=>course(id)).filter(Boolean);
   const done=courses.filter(c=>progress(c)===100).length;
   return cardHead(item.title,item.intro||'按顺序完成路径中的课程。',linkBtn('返回',href('paths'),'back'))+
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
  const rows=page.items.map(item=>{
   const count=(item.courseIds||[]).length;
   return `<tr><td><a href="${href('paths',item.id)}"><strong>${esc(item.title)}</strong></a></td>
    <td>${esc(item.audience)}</td><td>${count} 门</td>
    <td>${chip(item.published?'已发布':'草稿',item.published?'success':'neutral')}</td>
    <td>${manage?rowActions(item.title,
     btn('编辑','path-edit','edit',false,`data-id="${esc(item.id)}"`)+
     btn(item.published?'取消发布':'发布','path-publish',item.published?'x':'check',false,`data-id="${esc(item.id)}"`)+
     btn('删除','path-remove','trash',false,`data-id="${esc(item.id)}" data-danger`)):linkBtn('查看',href('paths',item.id))}</td></tr>`;
  }).join('');
  return cardHead('学习路径','按岗位或主题串联多门课程。',header)+
   `<section class="panel pad">${rows?table(['名称','可见范围','课程数','状态','操作'],rows)+page.footer:empty('暂无学习路径。')}</section>`;
 }

 function pathDialog(item,removing=false){
  const current=item||{id:uid(),title:'',intro:'',audience:'全公司',published:false,courseIds:[],revision:0};
  if(removing){
   modal('删除学习路径',platformForm('path',identity(current)+hiddenValue('remove',true)+
    confirmationImpact(current.title,'删除后学员将无法再看到该路径。'),'确认删除',true));
   return;
  }
  const selected=new Set(current.courseIds||[]);
  const options=S.courses.filter(c=>c.status==='已发布').map(c=>
   `<label class="check"><input type="checkbox" name="courseIds" value="${esc(c.id)}" ${selected.has(c.id)?'checked':''}>${esc(c.title)}</label>`).join('');
  modal(item?'编辑学习路径':'新建学习路径',platformForm('path',identity(current)+
   fieldText('title','路径名称',current.title,80)+
   fieldArea('intro','简介',current.intro||'',500,false)+
   audienceField(current.audience)+
   hiddenValue('published',current.published?'1':'')+
   `<fieldset class="permission-options"><legend>包含课程（按勾选顺序）</legend>${options||'<p class="footnote">暂无已发布课程。</p>'}</fieldset>`,
   '保存路径'));
 }

 function bulletinDialog(item,remove){
  if(remove&&!item)return;
  modal(remove?'删除公告':item?'编辑公告':'新建公告',platformForm('announcement',identity(item)+
   (remove?hiddenValue('remove','1')+confirmationImpact(item.title,'删除后公告会从公告列表移除，受众不会再收到此公告。此前已送达的通知保留。'):
    fieldText('title','标题',item?.title)+fieldArea('content','正文',item?.content,3000)+audienceField(item?.audience)+
    checkbox('pinned','首页置顶',item?.pinned)+checkbox('published','发布公告并通知受众',item?.published)),remove?'确认删除':'保存公告',remove));
 }

 function resourcesView(){
  const accept=`.mp4,.webm,.pptx${connected?.supportsConversion?',.pdf':''}`;
  return cardHead('资源库','批量上传课件供课程引用，查看转换进度与引用关系。未引用的资源可删除。',
   `<div class="actions">${btn('批量上传','library-upload-pick','plus',true)}
    <input type="file" id="library-upload" hidden multiple accept="${accept}"></div>`)+
   `<p class="footnote">支持 MP4、WebM、PPTX${connected?.supportsConversion?' 和 PDF':''}，单个最大 ${courseUploadLimit}。课程老师可在课程编辑中直接引用，无需重复上传。</p>
   <p id="library-upload-status" class="footnote chapter-upload-status" role="status"></p>
   <div class="resource-panel">${panel('课件与素材','<div data-platform-load="library" aria-live="polite">正在加载…</div>')}</div>`;
 }
 function resourceTable(items){
  return items.length ? table(['文件','状态','引用课程','大小','操作'],items.map(it=>{
   const convert=connected.supportsConversion&&it.attachable&&Object.hasOwn(conversionActions,it.storage)?
    btn(it.direct&&it.storage==='failed'?'重试生成清晰度':conversionActions[it.storage],'queue-resource','file',false,`data-id="${esc(it.id)}"`):'';
   const remove=it.deletable?btn('删除','delete-resource','trash',false,`data-id="${esc(it.id)}" data-name="${esc(it.filename)}" data-danger`):'';
   return `<tr>
   <td><strong>${esc(it.filename)}</strong></td><td>${chip(resourceProgressLabel(it),it.direct||it.quickPreview||it.storage==='ready'?'success':['queued','working','failed'].includes(it.storage)?'amber':'neutral')}</td>
   <td>${it.courses.map(c=>`<a class="linkbtn" href="${href('editor',c.id,'detail')}">${esc(c.title)}</a>`).join(' · ')||'—'}</td>
   <td>${(it.size/1024/1024).toFixed(1)} MB</td>
   <td>${convert||remove?rowActions(it.filename,convert+remove):'—'}</td></tr>`;
  }).join(''))
   :empty('暂无上传资源。可点击「批量上传」添加课件。');
 }
 async function uploadLibraryFiles(files){
  if(!files?.length||uploading)return;
  const status=document.getElementById('library-upload-status');
  const list=[...files];
  uploading=true;
  if(status){status.classList.remove('error');status.textContent=`准备上传 ${list.length} 个文件…`;}
  let done=0,failed=0;
  try{
   for(const file of list){
    const ext=file.name.split('.').pop().toLowerCase();
    const ok=ext==='pptx'||(ext==='pdf'&&connected?.supportsConversion)||['mp4','webm'].includes(ext);
    if(!ok){failed++;if(status)status.textContent=`已跳过不支持的文件：${file.name}`;continue;}
    if(file.size>courseUploadMaxBytes){failed++;if(status)status.textContent=`${file.name} 超过上传上限`;continue;}
    const label=`正在上传（${done+1}/${list.length}）`;
    try{
     let duration;
     if(['mp4','webm'].includes(ext)&&!connected?.supportsConversion)duration=await videoDuration(file);
     await uploadToService(file,{duration,updateStatus:message=>{
      if(status)status.textContent=`${label} ${message.replace(/^正在上传课件\s*/,'')}`;
     }});
     done++;
    }catch(error){
     failed++;
     if(status){status.textContent=`${file.name}：${error.message||'上传失败'}`;status.classList.add('error');}
    }
   }
   if(status){
    status.classList.toggle('error',failed>0&&!done);
    status.textContent=failed?`完成 ${done} 个，失败 ${failed} 个。`:`已上传 ${done} 个文件到资源库。`;
   }
   if(done){refreshLibraryPage?.();toast(failed?`已上传 ${done} 个，${failed} 个失败`:`已上传 ${done} 个资源`);}
  }finally{uploading=false;}
 }
 function auditTable(items){
  return items.length?table(['时间','操作者','操作','对象'],items.map(row=>`<tr><td>${esc(new Date(row.created).toLocaleString('zh-CN'))}</td><td>${esc(row.actor)}</td><td>${esc(row.action)}</td><td>${esc(row.object)}</td></tr>`).join('')):empty('暂无操作记录。');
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
 function watchResourceConversions(target, library) {
  const controller=new AbortController();
  let timer, libraryRows, lastPage;
  const draw=()=>{
   if(!libraryRows)return;
   const page=sliceList('library',libraryRows);
   const fingerprint=JSON.stringify(page);
   if(fingerprint!==lastPage){
    target.innerHTML=resourceTable(page.items)+page.footer;
    lastPage=fingerprint;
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
     libraryRows=rows;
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
  const rows=items.filter(it=>it.attachable&&it.storage!=='failed').map(it=>`<div class="row">
    <div class="grow"><b>${esc(it.filename)}</b><p>${esc(resourceProgressLabel(it))}${it.courses.length?` · 已被 ${it.courses.length} 门课程引用`:''}</p></div>
    ${btn(adding?'添加':'替换','resource-attach','plus',false,`data-id="${it.id}"${adding?'':` data-index="${replaceIndex}"`}`)}
    </div>`).join('');
  modal(adding?'从资源库添加章节':'替换章节资源',rows||empty('资源库还没有可用课件。请先到资源库批量上传。',
   platformEnabled()?linkBtn('打开资源库',href('resources'),'folder'):''));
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
  return `<fieldset class="permission-options quiz-question"><legend>第 ${number} 题</legend>
   <label class="field">题型<select data-question-type>${[['single','单选'],['multiple','多选'],['boolean','判断']].map(([v,l])=>opt(v,item?.type||'single',l)).join('')}</select></label>
   ${fieldText('prompt','题干',item?.prompt,500)}
   <p class="footnote">勾选正确答案。判断题使用前两个选项，分别为正确和错误。</p>
   <div class="quiz-options">${Array.from({length:Math.max(4,opts.length)},(_,i)=>`<label class="quiz-option"><input type="checkbox" data-answer aria-label="第 ${i+1} 个选项为正确答案" ${item?.answers.includes(i)?'checked':''}><input data-option maxlength="150" aria-label="选项 ${i+1}" placeholder="选项 ${i+1}" value="${esc(opts[i])}"></label>`).join('')}</div>
   ${action('移除此题','quiz-remove-question')}
  </fieldset>`;
 }
 async function quizDialog(id,edit){
  const page=location.hash;
  const quiz=await requestJson('/api/quiz?course='+encodeURIComponent(id)+(edit?'&edit=1':''));
  if(page!==location.hash)return;
  const fields=hiddenValue('course',id)+hiddenValue('revision',quiz.revision||0);
  if(edit){
   modal('配置课程测验',platformForm('quiz',fields+checkbox('enabled','启用测验',quiz.enabled)+
    `<div class="formgrid">
     <label class="field">及格分<input type="number" name="passing" min="1" max="100" value="${quiz.passing||60}"></label>
     <label class="field">最大提交次数<input type="number" name="maxAttempts" min="1" max="50" value="${quiz.maxAttempts||3}"></label>
    </div>`+
    `<div id="quiz-questions">${(quiz.questions||[]).map((q,i)=>quizQuestion(i+1,q)).join('')}</div>`+
    btn('添加题目','quiz-add-question','plus'),'保存测验'));
   return;
  }
  if(!quiz.enabled){modal('课程测验',empty('当前课程暂无测验。'));return;}
  const previous=quiz.history.length?table(['日期','成绩','结果'],quiz.history.map(r=>`<tr><td>${esc(r.created)}</td><td>${r.score}</td><td>${r.passed?'已通过':'未通过'}</td></tr>`).join('')):'';
  const eligible=quiz.eligible&&!quiz.history.some(n=>n.passed)&&quiz.history.length<quiz.maxAttempts;
  const message=quiz.history.some(n=>n.passed)?'已通过测验。':quiz.history.length>=quiz.maxAttempts?'提交次数已用完。':'请先完成课程全部章节。';
  const questions=quiz.questions.map((q,i)=>`<fieldset class="permission-options quiz-answer"><legend>${i+1}. ${esc(q.prompt)}</legend>
   ${q.options.map((option,j)=>`<label class="check"><input type="${q.type==='multiple'?'checkbox':'radio'}" name="answer-${i}" value="${j}">${esc(option)}</label>`).join('')}</fieldset>`).join('');
  modal('课程测验',`<p class="meta">及格分 ${quiz.passing} · 已提交 ${quiz.history.length} / ${quiz.maxAttempts} 次</p>${previous}`+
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
     case 'library-picker': await resourceLibraryDialog(index); break;
     case 'library-upload-pick':
      if(uploading){toast('请等待资源准备完成');return;}
      document.getElementById('library-upload')?.click(); break;
     case 'resource-attach': {
      const draft=editDraft;
      const item=await requestJson('/api/resource?id='+encodeURIComponent(id));
      if(!draft||draft!==editDraft)return;
      const adding=index===undefined||index==='';
      if(adding){
       const title=(item.filename||'').replace(/\.[^.]+$/,'').slice(0,100)||'未命名章节';
       draft.chapters.push({...item,id:uid(),title});
       closeModal();render();toast('已从资源库添加章节');
      }else{
       const at=Number(index),old=draft.chapters[at];
       if(!old)return;
       draft.chapters[at]={...item,id:uid(),title:old.title};
       closeModal();render();toast('章节资源已替换');
      }
      break;
     }
     case 'delete-resource':
      modal('删除资源',platformForm('delete-asset',hiddenValue('id',id)+
       confirmationImpact(name||'资源','删除后无法恢复。仅未被任何课程（含草稿与回收站）引用的资源可删除。'),'确认删除',true));
      break;
     case 'caption-pick': document.getElementById('caption-upload').dataset.index=index;document.getElementById('caption-upload').click();break;
     case 'caption-remove': delete editDraft.chapters[Number(index)].captions;render();break;
     case 'queue-resource': await post('queue-asset',{id});render();toast('已加入转换队列');break;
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
     case 'dingtalk-map-add':{
      const list=document.getElementById('dingtalk-map-list');
      if(!list)break;
      list.insertAdjacentHTML('beforeend',`<div class="formgrid dingtalk-map-row">
        <label class="field">钉钉部门 ID<input data-ding-id maxlength="64" value=""></label>
        <label class="field">映射到部门<select data-ding-dept>${depts.map(d=>opt(d,depts[0])).join('')}</select></label>
        ${action('移除','dingtalk-map-remove')}
       </div>`);
      mountDropdowns(list);
      break;
     }
     case 'dingtalk-map-remove':button.closest('.dingtalk-map-row')?.remove();break;
     case 'dingtalk-map-save':{
      const items=[...document.querySelectorAll('.dingtalk-map-row')].map(row=>({
       ding_dept_id:row.querySelector('[data-ding-id]')?.value.trim()||'',
       dept_name:row.querySelector('[data-ding-dept]')?.value||''
      })).filter(item=>item.ding_dept_id&&item.dept_name);
      await post('dingtalk-dept-map',{items});
      toast('钉钉部门映射已保存');
      break;
     }
     case 'quiz-add-question':{
      const list=document.getElementById('quiz-questions');
      if(list.children.length<50)list.insertAdjacentHTML('beforeend',quizQuestion(list.children.length+1));
      mountDropdowns(list);
      break;
     }
     case 'quiz-remove-question': {
      button.closest('.quiz-question').remove();
      document.querySelectorAll('.quiz-question legend').forEach((node,i)=>node.textContent='第 '+(i+1)+' 题');
      break;
     }
     default: return;
    }
   }catch(err){toast(err.message);}
  });

  document.addEventListener('change',async e=>{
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
    await updateServerView();
    if(op==='take-quiz'){
     toast('测验得分 '+result.score+' 分 · '+(result.passed?'已通过':'未通过'));
     await quizDialog(data.course,false);
    }else if(op==='moderation'){
     toast('审核结果已保存');await discussionDialog(data.course);
    }else if(op==='delete-asset'){closeModal();toast('资源已删除');}
    else toast(op==='discussion'?'已提交审核':'已保存');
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
