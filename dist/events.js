
 function deliver(blob,name){const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),2500)}
 function workbook(headers,rows){const enc=new TextEncoder(),xml=x=>String(x).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');const main='http://schemas.openxmlformats.org/spreadsheetml/2006/main',pkg='http://schemas.openxmlformats.org/package/2006/relationships',rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const sheet=`<worksheet xmlns="${main}"><cols>${headers.map((v,i)=>`<col min="${i+1}" max="${i+1}" width="${i===0?28:22}" customWidth="1"/>`).join('')}</cols><sheetData>${[headers,...rows].map((row,i)=>`<row r="${i+1}">${row.map((v,j)=>{const ref=String.fromCharCode(65+j)+(i+1);return typeof v==='number'?`<c r="${ref}"><v>${v}</v></c>`:`<c r="${ref}" t="inlineStr"><is><t xml:space="preserve">${xml(v)}</t></is></c>`}).join('')}</row>`).join('')}</sheetData></worksheet>`;
  const entries={'[Content_Types].xml':'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>','_rels/.rels':`<Relationships xmlns="${pkg}"><Relationship Id="rId1" Type="${rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>`,'xl/workbook.xml':`<workbook xmlns="${main}" xmlns:r="${rel}"><sheets><sheet name="学习报表" sheetId="1" r:id="rId1"/></sheets></workbook>`,'xl/_rels/workbook.xml.rels':`<Relationships xmlns="${pkg}"><Relationship Id="rId1" Type="${rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`,'xl/worksheets/sheet1.xml':sheet};
  const chunks=[],central=[];let off=0,centralLen=0;
  const bytes=(len,fields)=>{const a=new Uint8Array(len),dv=new DataView(a.buffer);for(const [pos,num,size] of fields)size===4?dv.setUint32(pos,num,true):dv.setUint16(pos,num,true);return a};
  for(const [name,body] of Object.entries(entries)){const n=enc.encode(name),b=enc.encode(body);let crc=-1;for(const k of b){crc^=k;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}crc=(crc^-1)>>>0;
   const lh=bytes(30,[[0,0x04034b50,4],[4,20,2],[12,33,2],[14,crc,4],[18,b.length,4],[22,b.length,4],[26,n.length,2]]);
   const cd=bytes(46,[[0,0x02014b50,4],[4,20,2],[6,20,2],[14,33,2],[16,crc,4],[20,b.length,4],[24,b.length,4],[28,n.length,2],[42,off,4]]);
   chunks.push(lh,n,b);central.push(cd,n);off+=lh.length+n.length+b.length;centralLen+=cd.length+n.length
  }
  const total=Object.keys(entries).length,end=bytes(22,[[0,0x06054b50,4],[8,total,2],[10,total,2],[12,centralLen,4],[16,off,4]]);
  return new Blob([...chunks,...central,end],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})
 }
 let previewPage=0,previewChapter=-1,previewObject='';
 function showPreviewPage(stage,ch,page) {
  if(page<0||page>=ch.slides.length)return;
  previewPage=page;
  stage.querySelector('.deck').innerHTML=slideContent(ch,page,`课件预览 · ${page+1} / ${ch.slides.length}`);
  stage.querySelector('[data-act="preview-prev"]').disabled=page===0;
  stage.querySelector('[data-act="preview-next"]').disabled=page===ch.slides.length-1;
 }
 function preview(ch,i) {
  if(!ch)return;
  if(ch.kind==='slides'){
   previewChapter=i;
   const pager=`<div class="actions">${btn('上一页','preview-prev','left',false,`data-index="${i}"`)}${btn('下一页','preview-next','chevr',false,`data-index="${i}"`)}</div>`;
   modal(ch.title,`<div class="slide-stage" data-media-stage><div class="watermarked-media"><div class="deck"></div>${learningWatermark()}</div><div class="media-bar">${pager}${slideFullscreenButton()}</div>
    <p class="footnote">可用 ← → 或 PageUp / PageDown 翻页。</p></div>`);
   showPreviewPage(dlg.querySelector('.slide-stage'),ch,0);
   return;
  }
  previewChapter=-1;
  modal(ch.title,`<div class="media">${videoStage('preview-video',false)}</div>`);
  const v=document.getElementById('preview-video');
  mountVideoControls(v);
  if(ch.asset&&connected){
   const rendition=S.renditions?.[ch.asset];
   const id=encodeURIComponent(ch.asset);
   v.src=rendition?.kind==='video'&&rendition.quality&&!rendition.direct
    ?'/api/stream/'+id+'/standard.mp4'
    :'/api/media/'+id;
  }
  else if(ch.asset)getBlob(ch.asset).then(blob=>{
   if(!v.isConnected||!dlg.open)return;
   if(!blob){toast('缺少视频文件');return;}
   previewObject=URL.createObjectURL(blob);v.src=previewObject;
  });
  else v.src=mediaUrl(ch.src);
 }

 async function toggleMediaFullscreen(stage) {
  stage.classList.remove('video-touch-controls');
  if(document.fullscreenElement===stage){await document.exitFullscreen();return;}
  if(stage.classList.contains('media-full-window')){stage.classList.remove('media-full-window');return;}
  if(stage.requestFullscreen){
   try{await stage.requestFullscreen();return;}catch{}
  }
  stage.classList.add('media-full-window');
 }

 document.addEventListener('contextmenu', e=>{
  if(e.target.closest?.('.watermarked-media'))e.preventDefault();
 });
 dlg.addEventListener('close',()=>{if(previewObject){URL.revokeObjectURL(previewObject);previewObject=''}});
 dlg.addEventListener('click',e=>{if(e.target!==dlg)return;const b=dlg.getBoundingClientRect();if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)closeModal()});
 function reminders(){S.reminders??={};for(const t of mine()){if(taskDone(t)||![1,3].includes(days(t)))continue;const k=t.id+':'+t.due+':'+days(t);if(!S.reminders[k]){notice('学习任务即将截止',`${course(t.course).title} 将于 ${t.due} 截止。`);S.reminders[k]=true}}save()}
 const openCatalogFilters=()=>document.querySelector('.catalog-filter-menu[open]');
 document.addEventListener('toggle',e=>{
  const menu=e.target;
  if(!menu.matches?.('.row-action-menu'))return;
  if(e.newState==='closed'){
   delete menu.dataset.positioned;
   return;
  }
  placeDropdownPopup(menu,menu.previousElementSibling);
 },true);
 document.addEventListener('click',e=>{
  const filters=openCatalogFilters();
  if(filters&&!filters.contains(e.target))filters.open=false;
  const item=e.target.closest('.row-action-menu a,.row-action-menu button:not(:disabled)');
  if(item){
   const menu=item.closest('.row-action-menu');
   menu.hidePopover();
   menu.previousElementSibling.focus({preventScroll:true});
  }
 },true);
 document.addEventListener('scroll',e=>{
  const menu=document.querySelector('.dropdown-popup:popover-open');
  if(menu&&!menu.contains(e.target))menu.hidePopover();
 },true);
 window.addEventListener('resize',()=>document.querySelector('.dropdown-popup:popover-open')?.hidePopover());
 document.addEventListener('click',async e=>{
  if(document.body.classList.contains('menuopen')&&e.target.closest('.sidebar a'))setMobileMenu(false);
  const b=e.target.closest('[data-act]');if(!b||b.disabled)return;const a=b.dataset.act,id=b.dataset.id,v=b.dataset.val,i=Number(b.dataset.index);if(b.tagName==='BUTTON')e.preventDefault();
  if(a==='toggle-nav'){toggleNavigation();return}
  if(a==='close-nav'){setMobileMenu(false);return}
  if(a==='close'){closeModal();return}
  if(a==='list-page'){
   const key=b.closest('[data-list-key]').dataset.listKey, page=Number(v);
   if(page===listPages.get(key))return;
   listPages.set(key,page);
   pendingPageFocus=key;
   if(key==='audit')loadAuditPage(document.querySelector('[data-platform-load="audit"]'));
   else if(key==='library')refreshLibraryPage?.();
   else if(key==='task-roster'&&loadedTask?.id===current()[1]){
    renderTaskDetail(document.getElementById('task-detail'),loadedTask);
    restorePageFocus(key);
   }
   else{render();restorePageFocus(key);}
   return;
  }
  if(a==='course-trash-view'){
   if(!courseToolsAvailable())return;
   courseTrash=!courseTrash;
   render();
   document.querySelector('#main [data-act="course-trash-view"]')?.focus();
   return;
  }
  if(a==='course-delete'){
   if(!courseTrash)confirmCourseDelete(course(id));
   return;
  }
  if(a==='course-purge'){confirmCoursePurge(id);return}
  if(a==='course-trash-settings'){courseTrashSettings();return}
  if(a==='profile'||a==='notifications'){go(a);return}
  if(a==='learn-tab'){selectLearningTab(v);return}
  if(a==='rec'||a==='group'||a==='task-tab'||a==='report-tab'||a==='detail-tab'){
   if(a==='report-tab'){listPages.delete('report');listPages.delete('report-depts');}
   transient[{rec:'rec',group:'group','task-tab':'task','report-tab':'report','detail-tab':'detailTab'}[a]]=v;
   render();
   if(a==='rec')document.querySelector('.sectabs [aria-pressed="true"]')?.focus({preventScroll:true});
   if(a==='report-tab')document.querySelector(`.report-detail-panel .tab.sel`)?.focus({preventScroll:true});
   if(a==='task-tab')document.querySelector('.tabbar .tab.sel')?.focus({preventScroll:true});
   if(a==='detail-tab')document.querySelector('.tabbar .tab.sel')?.focus({preventScroll:true});
   return;
  }
  if(a==='read'||a==='read-all'){S.notices.forEach(n=>{if(a==='read-all'||n.id===id)n.read=true});save();render();return}
  if(a==='reset-filters'){
   Object.assign(transient,{q:'',cat:'',tag:'',st:'',dept:'',required:'',sort:'最新发布'});
   render();
   document.querySelector('#catalog-form [name=query]')?.focus({preventScroll:true});
   return;
  }
  if(a==='catalog-category'){
   if(v&&!subjects.includes(v))return;
   const scroll=b.closest('.catalog-categories').scrollLeft;
   transient.q=document.querySelector('#catalog-form [name=query]').value.trim();
   transient.cat=v;
   render();
   const categories=document.querySelector('.catalog-categories');
   categories.scrollLeft=scroll;
   categories.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
   return;
  }
  if(a==='clear-catalog-filter'&&['q','tag','st','dept','required'].includes(v)){
   transient[v]='';
   render();
   const selector=v==='q'?'#catalog-form [name=query]':'.catalog-filter-trigger';
   document.querySelector(selector)?.focus({preventScroll:true});
   return;
  }
  if(a==='report-toggle-filters'){
   transient.reportAdvanced=!transient.reportAdvanced;
   b.setAttribute('aria-expanded',String(transient.reportAdvanced));
   document.getElementById('report-advanced').hidden=!transient.reportAdvanced;
   return;
  }
  if(a==='reset-report-filters'){
   listPages.delete('report');
   listPages.delete('report-depts');
   Object.assign(transient,{reportDept:'',reportCourse:'',reportTask:'',reportFrom:'',reportTo:'',reportAdvanced:false});
   render();
   focusSelect(document.querySelector('[data-rfilter="reportDept"]'));
   return;
  }
  if(a==='clear-report-filter'){
   if(v==='date'){
    applyReportDateRange('','');
   }else if(['reportDept','reportCourse','reportTask'].includes(v)){
    changeReportFilter(v,'');
   }
   return;
  }
  if(a==='catalog-toggle'){document.getElementById('learnlist')?.classList.toggle('expanded');return}
  if(a==='fullscreen'){
   const stage=b.closest('[data-media-stage]');
   if(stage)await toggleMediaFullscreen(stage);
   return;
  }
  if(mediaSession){const {c,ch,m,tick,check,showPage}=mediaSession;
   if(a==='slide-next'||a==='slide-prev'){tick();showPage((m.page||0)+(a==='slide-next'?1:-1));check();return}
   if(a==='note'){void saveLearningNote(c,ch);return}
   if(a==='download'){
    if(ch.kind!=='video'||!c.download||S.siteSettings?.videoDownload===false){toast('此课件仅支持在线学习');return;}
    try{
     let file;
     if(ch.asset){
      file=connected?await fetch('/api/media/'+encodeURIComponent(ch.asset)+'?download=1').then(response=>{
       if(!response.ok)throw Error();
       return response.blob();
      }):await getBlob(ch.asset);
     }else{
      const response=await fetch(connected?mediaUrl(ch.src)+'?download=1':mediaUrl(ch.src));
      if(!response.ok)throw Error();
      file=await response.blob();
     }
     if(!file)throw Error();
     deliver(file,ch.filename||ch.title+'.webm');
    }catch{toast('无法读取本节视频');}
    return;
   }
  }
  if(a==='unpublish'){
   const item=course(id);
   if(!canChangeCourseVisibility(item)||item.status!=='已发布')return;
   modal('确认下架课程',`<p>「${esc(item.title)}」下架后将从学员端隐藏，原有学习记录会保留。</p><div class="actions tabsection">${btn('取消','close')}${btn('确认下架','confirm-unpublish','',true,`data-id="${esc(id)}"`)}</div>`);
   return;
  }
  if(!connected&&(a==='confirm-unpublish'||a==='republish')){
   const item=course(id), republishing=a==='republish';
   if(!canChangeCourseVisibility(item))return;
   if(republishing ? item.status!=='已下架'||!(item.version>0) : item.status!=='已发布')return;
   item.status=republishing?'已发布':'已下架';
   save();render();toast(republishing?'课程已上架':'课程已下架');return;
  }
  if(editDraft&&canEdit()){
   if(uploading&&['ed-prev','ed-next','ed-jump','save-draft','publish','choose-resource','library-add','edit-cover','capture-cover','reset-cover'].includes(a)){toast('请等待资源准备完成');return}
   if(a==='ed-next'||a==='ed-prev'||a==='ed-jump'){
    const next=a==='ed-jump'?Number(v):editorStep+(a==='ed-next'?1:-1);
    if((a==='ed-jump'&&!course(editorKey))||!editorSteps[next]||next===editorStep||!captureDraft(a==='ed-next'))return;
    editorStep=next;
    render();
    if(a==='ed-jump')document.querySelector('.steps [aria-current="step"]')?.focus({preventScroll:true});
    return;
   }
   if(a==='save-draft'||a==='publish'){persistDraft(a==='publish');return}
   if(a==='choose-resource'){document.getElementById('media-upload')?.click();return}
   if(a==='edit-cover'){showCoverEditor(editDraft);return}
   if(a==='capture-cover'){void captureCourseCover();return}
   if(a==='reset-cover'){delete editDraft.cover;render();toast('已恢复默认封面，保存课程后生效');return}
   if(a==='chapter-up'&&i>0){const list=editDraft.chapters;[list[i-1],list[i]]=[list[i],list[i-1]];render();return}
   if(a==='chapter-remove'){editDraft.chapters.splice(i,1);render();return}
   if(a==='preview-resource'){preview(editDraft.chapters[i],i);return}
   if(a==='preview-next'||a==='preview-prev'){
    showPreviewPage(b.closest('.slide-stage'),editDraft.chapters[i],previewPage+(a==='preview-next'?1:-1));
    return;
   }
  }
  if(a==='assign-new'){assignment();return}
  if(a==='task-toggle-filters'&&canAssign()){
   taskAdvanced=!taskAdvanced;
   b.setAttribute('aria-expanded',String(taskAdvanced));
   document.getElementById('task-advanced-filters').hidden=!taskAdvanced;
   return;
  }
  if(a==='task-reset-filters'&&canAssign()){
   taskAdvanced=false;
   changeTaskFilters({query:'',course:'',phase:'',from:'',to:''},'#task-filters [name=query]');
   return;
  }
  if(a==='task-remove-filter'&&canAssign()){
   const values=v==='course'?{course:''}:{from:'',to:''};
   changeTaskFilters(values,'#task-filters .task-filter-toggle');
   return;
  }
  if(a==='task-reload'&&canAssign()){render();return}
  if(a==='task-roster-tab'&&loadedTask?.id===current()[1]&&rosterTabs.some(([key])=>key===v)){
   rosterTab=v;listPages.delete('task-roster');
   const panel=document.getElementById('task-detail');
   renderTaskDetail(panel,loadedTask);
   panel.querySelector('.task-roster-tabs .sel')?.focus({preventScroll:true});
   return;
  }
  if(a==='task-copy'&&canAssign()){await copyTaskReminder();return}
  if(['task-reschedule','task-end','task-withdraw'].includes(a)&&canAssign()){changeTask(a.slice(5));return}
  if(a==='remind'&&canAssign()){const t=scopedTasks().find(t=>t.id===id);if(!t)return;const pending=t.people.filter(p=>!taskDone(t,p));S.deliveries??=[];for(const p of pending){S.deliveries.push({p,task:id,date:day()});if(p==='me')notice('学习任务催办',`${course(t.course).title} 请在 ${t.due} 前完成。`)}t.reminded=day();save();track(t);toast(`已向 ${pending.length} 名未完成人员发出站内催办`);return}
  if(a==='export'&&canReport()){
   if(connected){
    const q=new URLSearchParams({
     tab:transient.report||'部门汇总',
     dept:transient.reportDept||'',
     course:transient.reportCourse||'',
     task:transient.reportTask||'',
     from:transient.reportFrom||'',
     to:transient.reportTo||''
    });
    location.assign('/api/report.xlsx?'+q.toString());
    toast('正在下载报表');
   }else{
    const d=reportRows(reportData());
    deliver(workbook(d.heads,d.rows),'知序学堂_'+transient.report+'_'+day()+'.xlsx');
    toast('报表已导出');
   }
  }
 });
 document.addEventListener('submit',e=>{const f=e.target;e.preventDefault();const fd=new FormData(f);
  if(f.id==='global-form'||f.id==='catalog-form'){
   transient.q=String(fd.get('query')||'').trim();
   if(f.id==='global-form'){
    Object.assign(transient,{cat:'',tag:'',st:'',dept:'',required:''});
    go('courses');
   }else{
    render();
    document.querySelector('#catalog-form [name=query]')?.focus({preventScroll:true});
   }
   return;
  }
  if(f.id==='task-filters'&&canAssign()){
   changeTaskFilters({},'#task-filters [name=query]');
   return;
  }
  if(f.id==='assign-form'&&canAssign()){const c=course(fd.get('course')),due=fd.get('due'),ids=[...new Set(fd.getAll('people'))].filter(id=>people.some(p=>p[0]===id&&scopedPerson(p)));if(!c||c.status!=='已发布'||!ids.length||due<day()){toast('请选择有效课程、截止日期和至少一名学员');return}
   if(ids.some(id=>c.visible!=='全公司'&&c.visible!==people.find(p=>p[0]===id)[2])){toast('所选人员中有人不在该课程的可见范围内');return}
   const t={id:uid(),course:c.id,title:String(fd.get('title')||'').trim()||c.title,courseTitle:c.title,due,people:ids,source:S.role==='部门管理员'?(leadDepts().includes(c.dept)?c.dept:myDept):'培训中心',late:fd.has('late')};S.tasks.unshift(t);if(ids.includes('me'))notice('收到新的学习任务',`请在 ${due} 前完成「${c.title}」。`);save();render();toast(`已向 ${ids.length} 名学员指派课程`)}
 });
 const applyTaskSearch=input=>{
  if(!canAssign()||!input?.matches?.('#task-filters [name=query]'))return;
  changeTaskFilters({query:input.value.trim()},'#task-filters [name=query]',input.selectionStart);
 };
 document.addEventListener('input',e=>{
  if(!e.isComposing&&e.target.matches?.('#task-filters [name=query]')){
   applyTaskSearch(e.target);
   return;
  }
  const chapterId=e.target.dataset.chapterTitle;
  if(!chapterId||!editDraft||!canEdit())return;
  const chapter=editDraft.chapters.find(item=>item.id===chapterId);
  if(chapter)chapter.title=e.target.value;
 });
 document.addEventListener('compositionend',e=>{
  if(e.target.matches?.('#task-filters [name=query]'))applyTaskSearch(e.target);
 });
 document.addEventListener('date-range-change',event=>{
  if(event.target.id==='task-due-range'&&canAssign())changeTaskFilters(event.detail,'#task-due-range .report-range-button');
 });
 document.addEventListener('change',e=>{
  const f=e.target;
  if(f.matches('#task-filters select[name]')&&canAssign()){
   changeTaskFilters({[f.name]:f.value},`#task-filters select[name="${f.name}"]`);
   return;
  }
  if(f.id==='admin-course-sort'&&Object.hasOwn(courseSortOptions,f.value)){
   listPages.delete('management-courses');
   adminCourseSort=f.value;
   render();
   focusSelect(document.getElementById(f.id));
   return;
  }
  if(f.dataset.filter){
   const key=f.dataset.filter;
   const keepOpen=Boolean(f.closest('.catalog-filter-menu[open]'));
   transient[key]=f.value;
   transient.q=document.querySelector('#catalog-form [name=query]')?.value.trim()||'';
   render();
   const field=document.querySelector(`[data-filter="${key}"]`);
   const menu=field?.closest('.catalog-filter-menu');
   if(keepOpen&&menu)menu.open=true;
   focusSelect(field);
   return;
  }
  if(f.dataset.rfilter){changeReportFilter(f.dataset.rfilter,f.value);return}
  if(f.id==='role-select'&&roles.includes(f.value)){S.role=f.value;editDraft=null;editorKey='';Object.assign(transient,{reportCourse:'',reportDept:'',reportTask:''});save();render();toast('已切换为'+S.role);return}
  if((f.id==='media-upload'||f.id==='cover-upload'||f.id==='library-upload')&&canEdit()){
   if(f.id==='library-upload'){
    const files=[...f.files];
    f.value='';
    void uploadLibraryFiles(files);
    return;
   }
   const file=f.files[0];
   f.value='';
   if(f.id==='media-upload')void uploadResource(file);
   else void uploadCoverImage(file);
  }
 });
 document.addEventListener('keydown',e=>{
  if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();document.querySelector('#global-form input')?.focus();return}
  if(e.key==='Escape'){
   const filters=openCatalogFilters();
   if(filters){e.preventDefault();filters.open=false;filters.querySelector('summary').focus();return}
   const media=document.querySelector('.media-full-window');
   if(media){e.preventDefault();media.classList.remove('media-full-window');return}
   if(document.body.classList.contains('menuopen'))setMobileMenu(false);
   return;
  }
  if(e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||e.isComposing)return;
  const target=e.target instanceof Element?e.target:null;
  if(target?.closest('input, textarea, select, [contenteditable]:not([contenteditable="false"])'))return;
  if(e.key===' '){
   if(target?.closest('button, a[href], summary, [role="button"], [role="combobox"]'))return;
   const stage=dlg.open?dlg.querySelector('.video-stage'):
    document.getElementById('video')?.closest('.video-stage');
   const play=stage?.querySelector('[data-video-control="play"]');
   if(!play)return;
   e.preventDefault();
   if(!e.repeat)play.click();
   return;
  }
  const next=e.key==='ArrowRight'||e.key==='PageDown';
  const prev=e.key==='ArrowLeft'||e.key==='PageUp';
  if(!next&&!prev)return;
  if(dlg.open&&previewChapter>=0&&editDraft?.chapters[previewChapter]?.kind==='slides'){
   const stage=dlg.querySelector('.slide-stage');
   if(!stage)return;
   e.preventDefault();
   showPreviewPage(stage,editDraft.chapters[previewChapter],previewPage+(next?1:-1));
   return;
  }
  if(mediaSession?.ch.kind==='slides'){
   e.preventDefault();
   const {m,tick,showPage,check}=mediaSession;
   tick();
   showPage((m.page||0)+(next?1:-1));
   check();
  }
 });
 // Consume one-shot migration links before or after their legacy page renders.
 function renderWithMigrationHandoff(){
  const [route,id]=current(), params=new URLSearchParams(location.hash.split('?')[1]||'');
  render();
  openOnboardingFromRoute();
  if(route==='courses'&&id&&params.get('quiz')==='1'&&connected&&visible(course(id))){
   history.replaceState(null,'',href('courses',id));
   quizDialog(id,false).catch(error=>toast(error.message));
  }
 }
 window.addEventListener('hashchange',()=>{if(current()[0]!=='editor'){editDraft=null;editorKey=''}transient.learnTab='笔记';transient.detailTab='课程介绍';renderWithMigrationHandoff();window.scrollTo(0,0)});
 if(!connected)reminders();renderWithMigrationHandoff();
