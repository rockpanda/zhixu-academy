
 let editDraft=null,editorKey='',editorRoute='',editorStep=0,uploading=false;
 const editorSteps=['基本信息','章节与资源','可见范围','预览发布'];
 const courseUploadMaxBytes=connected?.courseUploadMaxBytes??1024**3;
 const courseUploadLimit=`${courseUploadMaxBytes/1024**3} GiB`;
 const scopedTasks=()=>S.tasks.filter(t=>S.managedTasks?S.managedTasks.includes(t.id):S.role!=='部门管理员'||(leadDepts().includes(t.source)&&t.people.every(id=>leadDepts().includes(people.find(p=>p[0]===id)?.[2]))));
 function table(head,body,layout=''){
  return `<div class="tablewrap"><table${layout?` class="mobile-table ${layout}" role="table"`:''}><thead><tr>${head.map(v=>`<th>${esc(v)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
 }
 function listCell(label,content,attrs=''){
  return `<td role="cell" ${attrs}>${label?`<span class="mobile-cell-label" aria-hidden="true">${esc(label)}</span>`:''}<div class="mobile-cell-content">${content}</div></td>`;
 }
 // A record keeps one full-width title, labelled details and an optional action.
 function recordTable(head,rows,withActions=false){
  const body=rows.map(row=>`<tr role="row">${row.map((value,i)=>
   listCell(i===0||withActions&&i===head.length-1?'':head[i],value)).join('')}</tr>`).join('');
  return table(head,body,'mobile-records'+(withActions?' has-actions':''));
 }
 function newDraft(){return {id:uid(),art:'cloud',title:'',category:subjects.includes('技术研发')?'技术研发':subjects[0],author:displayName,owner:'me',dept:myDept,intro:'',chapters:[],tags:[],visible:'全公司',threshold:S.siteSettings?.threshold||90,dwell:S.siteSettings?.dwell||2,download:false,status:'草稿',date:day(),version:0}}
 function courseStatus(course,includeRevision=true) {
  const tone=course.status==='待审核'?'amber':course.status==='已发布'?'success':'neutral';
  return chip(course.status,tone)+(includeRevision?courseRevisionStatus(course):'');
 }

 function courseRevisionStatus(course) {
  const revision=S.edits[course.id];
  return revision?chip(revision.status==='待审核'?'修订待审核':'有修订','amber'):'';
 }

 function canChangeCourseVisibility(item) {
  return !!item && canPublish() && scope(item);
 }

 function republishButton(item, primary = true) {
  if (!canChangeCourseVisibility(item) || item.status !== '已下架' || !(item.version > 0)) return '';
  const unavailable = connected && !connected.supportsRepublish;
  const hint = unavailable ? ' disabled title="重新启动本地服务后可上架"' : '';
  return btn('上架', 'republish', 'arrowUp', primary, `data-id="${esc(item.id)}"${hint}`);
 }

 function reviewPublishButton(item, compact=false) {
  if(!connected||!canChangeCourseVisibility(item)||(S.edits[item.id]||item).status!=='待审核')return '';
  const label=S.edits[item.id]?'发布修订':compact?'发布':'发布课程';
  return btn(label,'publish-reviewed',compact?'':'check',true,`data-id="${esc(item.id)}"`);
 }

 function adminCourseDetails(id) {
  editorRoute='';
  const selected = course(id);
  const back = linkBtn('返回课程列表', href('editor'), 'back');
  if (!selected || !scope(selected)) return empty('课程不存在或无权查看。', back);

  const facts = [
    ['主讲人', selected.author],
    ['课程分类', selected.category],
    ['发布部门', selected.dept],
    ['可见范围', selected.visible]
  ];
  const rules = [];
  const hasVideo = selected.chapters.some(chapter => chapter.kind === 'video');
  const hasSlides = selected.chapters.some(chapter => chapter.kind === 'slides');
  if (hasVideo) {
   rules.push(['视频', `有效观看达到 ${selected.threshold}%（全站规则）`]);
   rules.push(['视频下载', selected.download ? '允许学员下载视频' : '仅在线播放']);
  }
  if (hasSlides) {
   rules.push(['课件', `逐页阅读，每页至少停留 ${selected.dwell} 秒（全站规则），仅在线预览`]);
  }
  const factsHTML = rows => `<dl class="admin-course-facts">${rows.map(([label, value]) =>
   `<div><dt>${esc(label)}</dt><dd>${esc(value || '未填写')}</dd></div>`).join('')}</dl>`;
  const editableChapters = new Set((S.edits[id]||selected).chapters.map(chapter=>chapter.id));
  const canLearn = visible(selected) && selected.chapters.length;
  const chapters = selected.chapters.map((chapter, index) => {
   const video = chapter.kind === 'video';
   return `<li class="row">
    <span class="tileicon">${ic(video ? 'video' : 'ppt')}</span>
    <div class="grow"><b>${index + 1}. ${esc(chapter.title)}</b>
      <p>${video ? `视频 · ${time(chapter.duration)}` : `课件 · ${chapter.slides.length} 页`}</p>
    </div>
    <div class="actions">${canLearn?linkBtn(video?'播放':'预览', href('learn',id,chapter.id), 'play'):''}
     ${editableChapters.has(chapter.id)?linkBtn('编辑章节', href('editor',id,'chapters',chapter.id), 'edit'):''}</div>
   </li>`;
  });
  const republish = republishButton(selected);
  const publish = reviewPublishButton(selected);
  const canReview = platformEnabled()&&canPublish();
  const controls = canReview&&(S.edits[id]||selected).status==='待审核'?
   btn('退回审核','reject-course','back',false,`data-id="${esc(id)}"`):'';
  const social = platformEnabled()&&canPublish()?btn('配置测验','quiz-edit','edit',false,`data-id="${esc(id)}"`):'';
  const actions = `<div class="actions">${back}${social}${linkBtn('编辑课程', href('editor', id), 'edit', !republish&&!publish)}${republish}${controls}${publish}</div>`;

  return `<div class="admin-course-detail">
   ${cardHead(selected.title, '', actions)}
   <div class="split">
    <section class="panel pad" aria-labelledby="admin-course-overview">
     <div class="detailhead">
      <div class="detailart">${courseArt(selected)}</div>
      <div class="grow">
       <div class="chips">${courseStatus(selected)}</div>
       <h2 id="admin-course-overview">课程简介</h2>
       <p class="admin-course-intro">${esc(selected.intro || '暂无课程简介。')}</p>
      </div>
     </div>
     ${factsHTML(facts)}
    </section>
    <section class="panel pad" aria-labelledby="admin-course-rules">
     <h2 id="admin-course-rules">学习规则</h2>
     ${factsHTML(rules)}
    </section>
   </div>
   <section class="panel pad tabsection" aria-labelledby="admin-course-chapters">
    <div class="sec-title"><h2 id="admin-course-chapters">章节目录 <span class="count">${chapters.length}</span></h2></div>
    ${chapters.length ? `<ol class="admin-course-chapters">${chapters.join('')}</ol>` : '<p class="footnote">暂无章节。</p>'}
   </section>
  </div>`;
 }

 const courseSortOptions = {
  newest: ['最近更新', (a,b) => (b.date||'').localeCompare(a.date||'')],
  oldest: ['最早更新', (a,b) => (a.date||'').localeCompare(b.date||'')],
  name: ['课程名称', (a,b) => a.title.localeCompare(b.title,'zh-CN',{numeric:true})],
  chapters: ['章节最多', (a,b) => b.chapters.length-a.chapters.length]
 };
 let adminCourseSort='newest', courseTrash=false;
 const courseToolsAvailable=()=>!!connected&&canPublish()&&Array.isArray(S.deletedCourses);
 const canPurgeCourses=()=>courseToolsAvailable()&&isSuperAdmin();
 const recycledCourses=()=>courseToolsAvailable()?S.deletedCourses.filter(scope).sort((a,b)=>b.deletedAt.localeCompare(a.deletedAt)):[];

 function courseManagementSort() {
  return `<div class="course-sort"><select class="searchinput" id="admin-course-sort" aria-label="课程排序" data-sort-icon>${Object.entries(courseSortOptions).map(([key,[label]])=>opt(key,adminCourseSort,label)).join('')}</select></div>`;
 }

 function courseTrashView(courses) {
  if(!courses.length)return empty('回收站暂无课程。');
  const page=sliceList('course-trash',courses,12,'门');
  const when=new Intl.DateTimeFormat('zh-CN',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Shanghai'});
  const rows=page.items.map(c=>[
   `<b>${esc(c.title)}</b>`,esc(c.dept),courseStatus(c),esc(when.format(new Date(c.deletedAt))),
   rowActions(c.title,btn('恢复','apply-course-operation','',false,`data-operation="restore" data-id="${esc(c.id)}"`)+
    (canPurgeCourses()?btn('永久删除','course-purge','trash',false,`data-id="${esc(c.id)}" data-danger`):''))
  ]);
  return `<section class="panel pad">${recordTable(['课程名称','发布部门','原状态','删除时间','操作'],rows,true)}${page.footer}</section>`;
 }

 function confirmCourseDelete(c) {
  if(!courseToolsAvailable()||!canChangeCourseVisibility(c))return;
  const target=`data-operation="delete" data-id="${esc(c.id)}" data-revision="${c.revision}"`;
  const affected=S.tasks.filter(task=>task.course===c.id).length;
  const detail='课程将移入回收站，学员在恢复前无法访问。学习记录会保留。'+(affected?`当前可见的 ${affected} 项关联任务也会暂时隐藏。`:'');
  modal('删除课程',`${confirmationImpact(c.title,detail)}
   <div class="actions course-confirm-actions">
    ${btn('取消','close')}
    <button type="button" class="btn danger" data-act="apply-course-operation" ${target}>确认移入回收站</button>
   </div>`);
 }

 function confirmCoursePurge(id) {
  if(!canPurgeCourses())return;
  const item=recycledCourses().find(course=>course.id===id);
  if(!item)return;
  const target=`data-operation="purge" data-id="${esc(item.id)}" data-revision="${item.revision}"`;
  modal('永久删除课程',`${confirmationImpact(item.title,'课程信息、学习记录和关联任务将永久删除，无法恢复。已上传的文件留在资源库。')}
   <div class="actions course-confirm-actions">${btn('取消','close')}<button type="button" class="btn danger" data-act="apply-course-operation" ${target}>确认永久删除</button></div>`);
 }

 function courseTrashSettings() {
  if(!canPurgeCourses()||!connected.supportsConversion)return;
  const settings=S.siteSettings;
  const choices=[[0,'关闭'],[7,'保留 7 天'],[30,'保留 30 天'],[90,'保留 90 天']];
  modal('自动清理',platformForm('course-trash-settings',`${hiddenValue('revision',settings.revision)}
   <label class="field">课程在回收站的保留时间<select name="days">${choices.map(([value,label])=>opt(value,settings.courseTrashRetentionDays??0,label)).join('')}</select></label>
   <p class="footnote">从移入回收站当天起计算。开启后，之前已超过保留期限的课程及其学习记录、关联任务也会永久删除。</p>`,'保存设置'));
 }

 function adminCourseCard(course) {
  const detail=href('editor',course.id,'detail');
  const id=`data-id="${esc(course.id)}"`;
  const canPublishCourse=canChangeCourseVisibility(course);
  const canOrganize=canPublishCourse&&courseToolsAvailable();
  const release=canPublishCourse&&course.status==='已发布'
   ? btn('下架','unpublish','arrowDown',false,id)
   : republishButton(course,false);
  const canFeature=!!connected&&S.featuredConfigured&&canPublishCourse&&course.status==='已发布';
  const featured=course.featured&&course.status==='已发布'?chip('精选','amber'):'';
  const extras=courseRevisionStatus(course)+(course.managementPinned?chip('置顶','amber'):'');
  const publish=reviewPublishButton(course,true);
  return `<article class="course course-tile admin-course-card">
   <a class="admin-course-link" href="${detail}" aria-label="查看${esc(course.title)}详情">
    ${courseCardContent(course,course.dept)}
    ${conversionSummary((S.edits[course.id]||course).chapters,
      (S.edits[course.id]||course).status==='草稿'&&conversionDraftId!==course.id?'draft':'card')}
   </a>
   <div class="admin-course-controls">
    <div class="admin-course-controls-row">
     ${featured}
     ${courseStatus(course,false)}
     ${rowActions(course.title,`
       ${linkBtn('编辑',href('editor',course.id),'edit')}
       ${publish}
       ${release}
       ${canFeature?btn(course.featured?'取消精选':'设置精选','toggle-featured','spark',false,id):''}
       ${canOrganize?btn(course.managementPinned?'取消置顶':'置顶','apply-course-operation','pin',false,
        `${id} data-operation="${course.managementPinned?'unpin':'pin'}" title="同时影响课程管理列表和首页推荐"`):''}
       ${canOrganize?btn('删除课程','course-delete','trash',false,`${id} data-danger`):''}`)}
    </div>
    ${extras?`<div class="admin-course-extra-status">${extras}</div>`:''}
   </div>
  </article>`;
 }

 let conversionDraftId=null;

 function conversionSummary(chapters, kind) {
  if(!platformEnabled())return '';
  const assets=[...new Set(chapters.map(chapter=>chapter.asset).filter(Boolean))];
  return assets.length?`<p class="conversion-summary conversion-summary--${kind}" data-conversion-assets="${esc(assets.join(','))}" data-conversion-kind="${kind}" role="status"></p>`:'';
 }

 function chapterConversionStatus(chapter) {
  return platformEnabled()&&chapter.asset?`<span class="chapter-conversion-status" data-conversion-asset="${esc(chapter.asset)}"></span>`:'';
 }

 function draftConversionNotice() {
  if(!conversionDraftId)return '';
  const entry=course(conversionDraftId);
  if(!entry||!scope(entry))return '';
  const draft=S.edits[entry.id]||entry;
  if(draft.status!=='草稿')return '';
  return `<section class="panel pad conversion-saved">
   <div class="grow">
    <h2>「${esc(draft.title)}」已保存为草稿</h2>
    <p class="footnote">可以离开此页，转换完成后再回来发布。</p>
    ${conversionSummary(draft.chapters,'saved')}
   </div>
   <div class="actions">
    ${linkBtn('查看资源库',href('resources'),'folder')}
    ${linkBtn('继续编辑',href('editor',draft.id),'edit')}
   </div>
  </section>`;
 }

 function chapterResourcesView(draft) {
  const chapters = draft.chapters.map((chapter, i) => {
   const video = chapter.kind === 'video';
   return `<div class="row chapter-resource">
    <span class="tileicon">${ic(video ? 'video' : 'ppt')}</span>
    <div class="grow">
     <label class="field">第 ${i+1} 章名称
      <input id="chapter-title-${esc(chapter.id)}" data-chapter-title="${esc(chapter.id)}" value="${esc(chapter.title)}" maxlength="100" required>
     </label>
     <p>${video ? '视频 · '+time(chapter.duration) : '课件 · '+chapter.slides.length+' 页'} ${chapterConversionStatus(chapter)}</p>
    </div>
    <div class="actions">
     ${i ? action('上移', 'chapter-up', `data-index="${i}"`) : ''}
     ${platformEnabled()?action('替换资源','library-picker',`data-index="${i}"`):''}
     ${video&&platformEnabled()?action(chapter.captions?'更换字幕':'添加字幕','caption-pick',`data-index="${i}"`):''}
     ${chapter.captions&&platformEnabled()?action('移除字幕','caption-remove',`data-index="${i}"`):''}
     ${action('移除', 'chapter-remove', `data-index="${i}"`)}
    </div>
   </div>`;
  });
  return `<div class="chapter-toolbar">
   <p class="footnote">可从资源库引用已有课件，或本地上传 MP4、WebM、PPTX${connected?.supportsConversion?'、PDF':''}（单个最大 ${courseUploadLimit}）。</p>
   <div class="actions">
    ${platformEnabled()?btn('从资源库添加','library-add','folder'):''}
    ${btn('上传课件', 'choose-resource', 'plus', true)}
    <input type="file" id="media-upload" hidden accept=".mp4,.webm,.pptx${connected?.supportsConversion?',.pdf':''}">
    <input type="file" id="caption-upload" accept=".vtt" hidden>
   </div>
  </div>
  <p id="upload-status" class="footnote chapter-upload-status" role="status"></p>
  <div class="chapter-resource-list">
   ${chapters.length ? chapters.join('') : empty('还没有章节，请上传课件。')}
  </div>
  ${coverSummaryView(draft)}`;
 }

 function editorView(id, section, chapterId) {
  if (!id) {
   editDraft = null;
   editorKey = '';
   editorRoute = '';
   if(!courseToolsAvailable())courseTrash=false;
   const compare=courseSortOptions[adminCourseSort][1];
   const courses=courseTrash?recycledCourses():S.courses.filter(scope).sort((a,b)=>
    Number(!!b.managementPinned)-Number(!!a.managementPinned)||compare(a,b));
   const addCourse=courseTrash?'':linkBtn('新建课程',href('editor','new'),'plus',true);
   const recycle=courseTrash?btn('返回课程列表','course-trash-view','back'):
    courseToolsAvailable()?btn('回收站','course-trash-view','trash'):'';
   const cleanupButton=courseTrash&&canPurgeCourses()&&connected.supportsConversion?btn('自动清理','course-trash-settings'):'';
   const headerActions=`<div class="actions course-header-actions">${courseTrash?'':courseManagementSort()}${recycle}${cleanupButton}${addCourse}</div>`;
   const page=courseTrash?null:sliceList('management-courses',courses,12,'门');
   const list=courseTrash?courseTrashView(courses):courses.length
    ? `<div class="coursegrid catalog-grid">${page.items.map(adminCourseCard).join('')}</div>${page.footer}`
    : empty('暂无可管理课程。');
   return `<div class="admin-course-page">
    ${cardHead(courseTrash?'课程回收站':'课程管理',`共 ${courses.length} 门课程${courseTrash?(S.siteSettings?.courseTrashRetentionDays?` · 保留 ${S.siteSettings.courseTrashRetentionDays} 天`:' · 自动清理已关闭'):''}`,headerActions)}
    ${courseTrash?'':courseModuleTabs('courses')}${courseTrash?'':draftConversionNotice()}${list}
   </div>`;
  }
  const existing=course(id);if(id!=='new'&&(!existing||!scope(existing)))return empty('无权编辑此课程。');
  if(editorKey!==id||!editDraft){
   editDraft=id==='new'?newDraft():structuredClone(S.edits[id]||existing);
   editorKey=id;
   editorRoute='';
  }
  if(editorRoute!==location.hash){
   const route=editorRoute=location.hash;
   editorStep=existing&&section==='chapters'?1:0;
   if(editorStep===1&&chapterId){
    requestAnimationFrame(()=>{
     if(location.hash===route)document.getElementById('chapter-title-'+chapterId)?.focus();
    });
   }
  }
  const d=editDraft;
  const steps=editorSteps.map((label,index)=>{
   const selected=index===editorStep;
   const state=selected?' aria-current="step"':'';
   const classes=selected?'step sel':'step';
   const text=`${index+1}. ${label}`;
   return existing
    ? `<button type="button" class="${classes}"${state} data-act="ed-jump" data-val="${index}">${text}</button>`
    : `<span class="${classes}"${state}>${text}</span>`;
  }).join('');
  let fields='';
  if(editorStep===0)fields=`<div class="formgrid"><label class="field">课程名称<input id="ed-title" value="${esc(d.title)}" maxlength="60" required placeholder="输入课程名称"></label><label class="field">主讲人<input id="ed-author" value="${esc(d.author)}" required maxlength="30"></label><label class="field">课程分类<select id="ed-category">${subjects.map(v=>opt(v,d.category)).join('')}</select></label><label class="field">发布部门<select id="ed-dept" ${allAdmin()||leadDepts().length>1?'':'disabled'}>${(allAdmin()?depts:leadDepts()).map(v=>opt(v,d.dept)).join('')}</select></label></div><label class="field">课程简介<textarea id="ed-intro" required maxlength="600" placeholder="说明适用对象，以及学完后能做什么。">${esc(d.intro)}</textarea></label>`;
  if(editorStep===0&&tags.length)fields+=`<fieldset class="permission-options"><legend>课程标签</legend><div class="formgrid">${tags.map(tag=>`<label class="check"><input type="checkbox" name="course-tags" value="${esc(tag)}" ${d.tags?.includes(tag)?'checked':''}>${esc(tag)}</label>`).join('')}</div></fieldset>`;
  if(editorStep===1)fields=chapterResourcesView(d);
  if(editorStep===2)fields=`<div class="editor-rule-grid">
   <fieldset class="editor-rule-group">
    <legend>可见范围与权限</legend>
    <label class="field">课程可见范围
     <select id="ed-visible">${['全公司',...depts].map(v=>opt(v,d.visible)).join('')}</select>
    </label>
    <div class="editor-rule-toggles">
     <label class="check"><input type="checkbox" id="ed-download" ${d.download?'checked':''}>允许学员下载视频</label>
     ${connected&&canPublish()?`<label class="check"><input id="ed-featured" type="checkbox" ${d.featured?'checked':''}>设为首页精选</label>`:''}
    </div>
   </fieldset>
  </div>`;
  if(editorStep===3)fields=`<div class="detailhead"><div class="detailart">${courseArt(d)}</div><div><span class="chip">${esc(d.category)}</span><h2>${esc(d.title)}</h2><p>${esc(d.intro)}</p><small>${esc(d.author)} · ${esc(d.dept)} · ${esc(d.visible)}可见</small></div></div><hr class="rule"><h3>章节预览</h3>${d.chapters.map((c,i)=>`<div class="row"><span class="tileicon">${ic(c.kind==='video'?'video':'ppt')}</span><span class="grow">${i+1}. ${esc(c.title)} ${chapterConversionStatus(c)}</span>${action('预览','preview-resource',`data-index="${i}"`)}</div>`).join('')}<p class="prompt">全站规则：视频有效观看比例 ${S.siteSettings?.threshold??d.threshold}% · 课件每页停留 ${S.siteSettings?.dwell??d.dwell} 秒 · ${d.download?'视频允许下载':'视频在线播放'} · PPT 仅在线预览</p>`;
  return cardHead(id==='new'?'新建课程':'编辑课程',id==='new'?'设置课程内容和发布范围。':`${existing.title} · ${existing.status}`,linkBtn('课程列表',href('editor'),'back'))+`<div class="panel pad"><nav class="steps" aria-label="课程编辑步骤">${steps}</nav><h2>${editorSteps[editorStep]}</h2>${d.reviewNote?`<p class="prompt">审核退回　${esc(d.reviewNote)}</p>`:''}<form id="editor-form">${fields}${conversionSummary(d.chapters,'editor')}<hr class="rule"><div class="editor-actions">
      ${btn('保存草稿','save-draft','save')}
      <div class="editor-step-actions">
       ${editorStep?btn('上一步','ed-prev','left'):''}
       ${editorStep<3?btn('下一步','ed-next','',true):btn(!canPublish()?'提交审核':existing?.status==='待审核'?'审核并发布':'发布课程','publish','check',true)}
      </div>
     </div></form></div>`
 }
 function captureDraft(validate){const d=editDraft;if(!d)return false;const f=document.getElementById('editor-form');if(!f)return false;if(validate&&!f.reportValidity())return false;const val=id=>document.getElementById(id)?.value.trim();
  if(editorStep===0){d.title=val('ed-title');d.author=val('ed-author');d.category=val('ed-category');d.dept=val('ed-dept');d.intro=val('ed-intro');d.tags=[...f.querySelectorAll('[name=course-tags]:checked')].map(input=>input.value);if(validate&&(!d.title||!d.author||!d.intro)){toast('请填写课程名称、主讲人和简介');return false}}
  if(editorStep===1&&validate&&!d.chapters.length){toast('请先添加至少一个章节');return false}
  if(editorStep===2){d.visible=val('ed-visible');d.download=document.getElementById('ed-download').checked;const featured=document.getElementById('ed-featured');if(featured)d.featured=featured.checked}
  return true
 }
 function persistDraft(publish){if(uploading||!editDraft||!canEdit()||!captureDraft(publish))return;const d=structuredClone(editDraft),old=course(d.id);if(old&&!scope(old))return;if(!d.title){toast('请先填写课程名称');return}
  d.chapters.forEach(chapter=>{chapter.title=chapter.title.trim();});
  if(d.chapters.some(chapter=>!chapter.title)){toast('请填写章节名称');return}
  if(publish&&(!d.intro||!d.author||!d.chapters.length)){toast('请补齐课程信息和章节');return}
  const approval=publish&&!canPublish();d.status=publish?(approval?'待审核':'已发布'):'草稿';d.date=day();
  if(['已发布','已下架'].includes(old?.status)&&(!publish||approval)){S.edits[d.id]=d}
  else{if(publish&&!approval)d.version=(old?.version||0)+1;if(old)S.courses[S.courses.indexOf(old)]=d;else S.courses.unshift(d);delete S.edits[d.id]}
  if(publish&&!approval&&visible(d))notice('课程已发布',d.title+' 已可在课程中心学习。');save();editDraft=null;editorKey='';go('editor');toast(publish?(approval?'课程已提交审核':'课程已发布'):'草稿已保存')
 }
 let dbPromise;
 function openDB(){if(!dbPromise)dbPromise=new Promise((resolve,reject)=>{const r=indexedDB.open('zhixu-media',1);r.onupgradeneeded=()=>r.result.createObjectStore('files');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});return dbPromise}
 async function putBlob(k,v){const db=await openDB();return new Promise((resolve,reject)=>{const t=db.transaction('files','readwrite');t.objectStore('files').put(v,k);t.oncomplete=resolve;t.onerror=()=>reject(t.error);t.onabort=()=>reject(t.error)})}
 async function getBlob(k){const db=await openDB();return new Promise((resolve,reject)=>{const req=db.transaction('files').objectStore('files').get(k);req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)})}
 async function pptPages(file) {
  const tailOffset = Math.max(0, file.size - 65557);
  const tail = new DataView(await file.slice(tailOffset).arrayBuffer());
  let end = tail.byteLength - 22;
  while (end >= 0 && (tail.getUint32(end, true) !== 0x06054b50 ||
   end + 22 + tail.getUint16(end+20, true) !== tail.byteLength)) end--;
  if (end < 0) throw Error('文件格式无效，请选择标准 PPTX。');
  const offset = tail.getUint32(end+16, true), size = tail.getUint32(end+12, true);
  if (size > 16*1024*1024 || offset+size > tailOffset+end) throw Error('无法读取 PPTX 目录。');
  const directory = new DataView(await file.slice(offset, offset+size).arrayBuffer());
  const files = new Map(), decoder = new TextDecoder();
  for (let pos=0; pos+46<=directory.byteLength;) {
   if (directory.getUint32(pos,true)!==0x02014b50) throw Error('PPTX 目录无效。');
   const nameLength=directory.getUint16(pos+28,true);
   const name=decoder.decode(directory.buffer.slice(pos+46,pos+46+nameLength));
   files.set(name,{off:directory.getUint32(pos+42,true),size:directory.getUint32(pos+20,true),real:directory.getUint32(pos+24,true),method:directory.getUint16(pos+10,true)});
   pos+=46+nameLength+directory.getUint16(pos+30,true)+directory.getUint16(pos+32,true);
  }
  async function xml(name) {
   const item=files.get(name);
   if(!item||item.real>32*1024*1024||![0,8].includes(item.method)) throw Error('此页无法离线预览。');
   const header=new DataView(await file.slice(item.off,item.off+30).arrayBuffer());
   if(header.byteLength!==30||header.getUint32(0,true)!==0x04034b50)throw Error('PPTX 文件结构无效。');
   const start=item.off+30+header.getUint16(26,true)+header.getUint16(28,true);
   const data=file.slice(start,start+item.size);
   const stream=item.method===0?data.stream():data.stream().pipeThrough(new DecompressionStream('deflate-raw'));
   const reader=stream.getReader(), decoder=new TextDecoder(), parts=[];
   let expanded=0;
   try{
    while(true){
     const {done,value}=await reader.read();
     if(done)break;
     expanded+=value.length;
     if(expanded>32*1024*1024)throw Error('此页无法离线预览。');
     parts.push(decoder.decode(value,{stream:true}));
    }
    parts.push(decoder.decode());
   } finally {void reader.cancel().catch(()=>{});}
   const parsed=new DOMParser().parseFromString(parts.join(''),'application/xml');
   if(parsed.querySelector('parsererror'))throw Error('PPTX 页面解析失败。');
   return parsed;
  }
  let pres, rels;
  try {
   pres=await xml('ppt/presentation.xml');
   rels=await xml('ppt/_rels/presentation.xml.rels');
  } catch {
   throw Error('无法读取 PPTX 目录，请尝试在多人版上传，或另存为 PPTX 后重试。');
  }
  const presentation=pres.documentElement;
  const isPresentationElement=(node,name)=>node.localName===name&&node.namespaceURI===presentation.namespaceURI;
  const slideList=[...presentation.children].find(node=>isPresentationElement(node,'sldIdLst'));
  const order=slideList?[...slideList.children].filter(node=>isPresentationElement(node,'sldId')):[];
  if(!order.length)throw Error('未读取到课件页。');
  if(order.length>1000)throw Error('PPTX 超过 1000 页，请拆成多个章节。');
  const targets=new Map([...rels.getElementsByTagNameNS('*','Relationship')].map(node=>[node.getAttribute('Id'),node.getAttribute('Target')]));
  const slides=[];
  for(const element of order) {
   let parts=[];
   try{
    const id=[...element.attributes].find(attr=>attr.localName==='id'&&attr.namespaceURI)?.value;
    const path=new URL(targets.get(id),'https://preview.invalid/ppt/presentation.xml');
    if(path.host!=='preview.invalid')throw Error();
    const page=await xml(decodeURIComponent(path.pathname.slice(1)));
    let remaining=900;
    for(const line of page.getElementsByTagNameNS('*','p')){
     const text=[...line.getElementsByTagNameNS('*','t')].map(t=>t.textContent).join('').trim().slice(0,remaining);
     if(text){parts.push(text);remaining-=text.length;}
     if(!remaining)break;
    }
   }catch{}
   if(!parts.length)parts=[`第 ${slides.length+1} 页`,'此页暂无离线文字预览，原件已留存。'];
   slides.push(parts);
  }
  return slides;
 }

 function videoDuration(file) {
  return new Promise((resolve,reject)=>{
   const video=document.createElement('video'), url=URL.createObjectURL(file);
   function finish(error) {
    clearTimeout(timer);
    const duration=video.duration;
    video.onloadedmetadata=video.onerror=null;
    video.removeAttribute('src');
    video.load();
    URL.revokeObjectURL(url);
    if(error)reject(Error(error));
    else if(Number.isFinite(duration)&&duration>0)resolve(duration);
    else reject(Error('没有可用的视频时长。'));
   }
   const timer=setTimeout(()=>finish('读取视频超时。'),10000);
   video.onloadedmetadata=()=>finish();
   video.onerror=()=>finish('浏览器无法播放这个视频。');
   video.preload='metadata';
   video.src=url;
  });
 }

 async function uploadResource(file) {
  if(!file||!editDraft||uploading)return;
  const draft=editDraft, result=document.getElementById('upload-status');
  uploading=true;
  result.classList.remove('error');
  result.textContent='正在准备课件…';
  try {
   const ext=file.name.split('.').pop().toLowerCase();
   const isSlide=ext==='pptx'||(ext==='pdf'&&connected?.supportsConversion);
   if(!isSlide&&!['mp4','webm'].includes(ext))throw Error('请选择支持的课件格式。');
   if(file.size>courseUploadMaxBytes)throw Error(`单个课件上传上限为 ${courseUploadLimit}。`);
   const chapter={id:uid(),title:file.name.replace(/\.[^.]+$/,'').slice(0,100),filename:file.name};
   const updateStatus=message=>{result.textContent=message;};
   let storage, quickPreview;
   if(isSlide){
    chapter.kind='slides';
    if(connected){
     if(!connected.supportsLargePptx)throw Error('请重启知序学堂服务并刷新页面后上传 PPTX。');
     const preview=await uploadToService(file,{updateStatus});
     if(!Array.isArray(preview.slides))throw Error('未能准备课件，请重试。');
     chapter.asset=preview.id;
     chapter.slides=preview.slides;
     chapter.pptImages=preview.pptImages;
     storage=preview.status;
     quickPreview=preview.quickPreview;
    }else chapter.slides=await pptPages(file);
   }else{
    chapter.kind='video';
    if(!connected?.supportsConversion)chapter.duration=await videoDuration(file);
   }
   if(editDraft!==draft)return;
   if(!chapter.asset){
    if(connected){
     const uploaded=await uploadToService(file,{duration:chapter.duration,updateStatus});
     chapter.asset=uploaded.id;
     chapter.duration=uploaded.duration??chapter.duration;
     storage=uploaded.status;
    }else {chapter.asset=uid();await putBlob(chapter.asset,file);}
   }
   if(chapter.kind==='video'&&storage!=='queued'&&coverEditorEnabled()&&editDraft===draft){
    result.textContent='正在获取视频封面…';
    const url=URL.createObjectURL(file);
    try{chapter.poster=await saveCoverImage(await captureVideoFrame(url))}catch{}
    finally{URL.revokeObjectURL(url)}
   }
   if(editDraft!==draft)return;
   draft.chapters.push(chapter);
   render();
   if(quickPreview&&storage==='queued')toast('PPTX 已可预览，可直接发布，原版式后台生成。');
   else toast(storage==='direct'?'视频已就绪，支持原画直播':storage==='queued'?'资源已上传，转换进度可在资源库查看':'资源已就绪');
  }catch(error){
   result.textContent=error.message||'上传失败，请重试。';
   result.classList.add('error');
  }finally{uploading=false;}
 }
 function assignment(){
  if(!canAssign())return;
  if(connected)return openBatchAssignment();
  const courses=S.courses.filter(c=>c.status==='已发布'&&(allAdmin()||c.visible==='全公司'||leadDepts().includes(c.visible)||leadDepts().includes(c.dept)));
  if(!courses.length){toast('请先发布一门课程');return}
  const assignable=S.assignable?new Set(S.assignable):null;
  const options=people.filter(person=>assignable?assignable.has(person[0]):scopedPerson(person));
  const departments=depts.filter(d=>allAdmin()||leadDepts().includes(d));
  modal('指派学习任务',`<form id="assign-form">
   <label class="field">任务名称<input name="title" maxlength="100" placeholder="默认使用课程名称"></label>
   <label class="field">必修课程<select name="course">${courses.map(c=>opt(c.id,'',c.title)).join('')}</select></label>
   <div class="formgrid">
    <label class="field">截止日期<input type="date" name="due" min="${day()}" value="${day(7)}" required></label>
    <label class="field">按部门选择<select id="assign-dept">${opt('','','手动选择人员')}${departments.map(d=>opt(d,'')).join('')}</select></label>
   </div>
   <div class="field">
    <span id="assignee-label">指派人员</span>
    <details class="assignee-picker">
     <summary class="searchinput" aria-labelledby="assignee-label assignee-summary">
      <span id="assignee-summary">请选择人员</span>${ic('down')}
     </summary>
     <div class="assignee-options">
      ${uiSearch({placeholder:'搜索姓名、账号或部门',label:'搜索指派人员',autocomplete:'off'})}
      <div class="assignee-list">${options.map(([id,name,dept])=>`<label class="check assignee-option">
       <input type="checkbox" name="people" value="${esc(id)}"><span>${esc(name)} · ${esc(dept)}</span></label>`).join('')}</div>
      <p class="meta assignee-empty" role="status" ${options.length?'hidden':''}>暂无可指派人员</p>
     </div>
    </details>
   </div>
   <label class="check"><input name="late" type="checkbox" checked>允许逾期完成任务</label>
   <hr class="rule"><button class="btn primary">确认指派</button>
  </form>`);

  const form=dlg.querySelector('#assign-form');
  const department=form.querySelector('#assign-dept');
  const summary=form.querySelector('#assignee-summary');
  const search=form.querySelector('input[type=search]');
  const list=form.querySelector('.assignee-list');
  const emptyResult=form.querySelector('.assignee-empty');
  const rows=[...list.querySelectorAll('.assignee-option')].map((row,index)=>{
   const [id,name,dept]=options[index];
   const account=id==='me'?connected?.user.id||id:id;
   return {row,dept,input:row.querySelector('input'),keywords:`${name} ${account} ${dept}`.toLowerCase()};
  });
  const updateSummary=()=>{
   const count=rows.filter(({input})=>input.checked).length;
   summary.textContent=count?`已选 ${count} 人`:'请选择人员';
  };
  department.addEventListener('change',()=>{
   for(const {input,dept} of rows)input.checked=dept===department.value;
   updateSummary();
  });
  list.addEventListener('change',()=>{
   department.value='';
   updateSummary();
  });
  const filterAssignees=()=>{
   const terms=search.value.toLowerCase().trim().split(/\s+/);
   let matches=0;
   for(const {row,keywords} of rows){
    row.hidden=!terms.every(term=>keywords.includes(term));
    if(!row.hidden)matches++;
   }
   emptyResult.textContent=rows.length?'未找到匹配人员':'暂无可指派人员';
   emptyResult.hidden=matches>0;
   list.scrollTop=0;
  };
  search.addEventListener('input',event=>{if(!event.isComposing)filterAssignees();});
  search.addEventListener('compositionend',filterAssignees);
  search.addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.isComposing)event.preventDefault()});
 }
 function reportData(filters=transient){
  const {reportCourse,reportDept,reportTask,reportFrom,reportTo}=filters;
  const cs=reportable().filter(c=>!reportCourse||c.id===reportCourse);
  const ps=people.filter(p=>(S.reportPeople?S.reportPeople.includes(p[0]):scopedPerson(p))&&(!reportDept||p[2]===reportDept));
  const inWindow=date=>(!reportFrom||date>=reportFrom)&&(!reportTo||date<=reportTo);
  const zone=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'});
  const study=(c,ch,p)=>{
   const m=mark(c.id,ch.id,p);
   if(!reportFrom&&!reportTo)return m;
   return m.updated&&inWindow(zone.format(new Date(m.updated*1000)))?m:{};
  };
  const tasks=S.tasks.filter(t=>t.state!=='withdrawn'&&cs.some(c=>c.id===t.course)&&(!reportTask||t.id===reportTask)&&inWindow(t.due));
  const pairs=tasks.flatMap(t=>ps.filter(p=>t.people.includes(p[0])).map(p=>({p,c:course(t.course),t,done:taskDone(t,p[0])})));
  const items=[],chapters=[];
  for(const c of cs){
   const counts=c.chapters.map(ch=>({course:c.title,chapter:ch.title,started:0,finished:0}));
   for(const p of ps){
    const assigned=pairs.some(x=>x.p===p&&x.c===c);
    if(reportTask&&!assigned)continue;
    const marks=c.chapters.map(ch=>study(c,ch,p[0]));
    const started=marks.some(r=>Object.keys(r).length);
    for(let i=0;i<marks.length;i++){
     if(Object.keys(marks[i]).length)counts[i].started++;
     if(marks[i].done)counts[i].finished++;
    }
    if(started||assigned){
     const pct=c.chapters.length?Math.floor(100*c.chapters.reduce((n,ch,i)=>n+fraction(c,ch,marks[i]),0)/c.chapters.length):0;
     const sec=marks.reduce((n,r)=>n+(r.seconds||0),0);
     items.push({c,p,pct,sec,started});
    }
   }
   chapters.push(...counts);
  }
  const optionalTask=!!reportTask&&tasks.some(t=>t.required===false);
  const metricPairs=pairs.filter(pair=>optionalTask||pair.t.required!==false);
  return {cs,ps,pairs,metricPairs,optionalTask,items,chapters}
 }
 const percent=(n,d)=>d?Math.round(100*n/d)+'%':'—';
 function reportDuration(items){
  const seconds=items.reduce((total,item)=>total+item.sec,0);
  if(seconds<60)return seconds?[Math.round(seconds),'秒']:[0,'分钟'];
  if(seconds<3600)return [Math.floor(seconds/60),'分钟'];
  return [Math.round(seconds/360)/10,'小时'];
 }
 function reportRows(d){const {cs,ps,items,metricPairs,optionalTask,chapters}=d;
  if(transient.report==='章节明细')return {heads:['课程','章节','开始人数','完成人数','未完成人数','未完成率'],
   rows:chapters.map(c=>[c.course,c.chapter,c.started,c.finished,c.started-c.finished,percent(c.started-c.finished,c.started)])};
  if(transient.report==='课程明细')return {heads:['课程','已开始人数','完成人数','课程完成率','学习分钟'],rows:cs.filter(c=>items.some(i=>i.c===c)).map(c=>{const s=items.filter(i=>i.c===c),done=s.filter(i=>i.pct===100).length,beg=s.filter(i=>i.started).length;return [c.title,beg,done,percent(done,beg),Math.round(s.reduce((n,i)=>n+i.sec,0)/6)/10]})};
  if(transient.report==='人员明细')return {heads:['姓名','部门','课程','学习进度',optionalTask?'任务完成 / 指派':'必修任务完成 / 指派','学习分钟'],rows:items.map(i=>{const ts=metricPairs.filter(x=>x.c===i.c&&x.p===i.p);return [i.p[1],i.p[2],i.c.title,i.pct+'%',ts.length?ts.filter(x=>x.done).length+' / '+ts.length:'选修',Math.round(i.sec/6)/10]})};
  return {heads:['部门','指派人次','完成人次',optionalTask?'任务完成率':'必修完成率','逾期未完成人次'],rows:[...new Set(ps.map(p=>p[2]))].map(dept=>{const ts=metricPairs.filter(x=>x.p[2]===dept),done=ts.filter(x=>x.done).length;return [dept,ts.length,done,percent(done,ts.length),ts.filter(x=>!x.done&&(!x.t.state||x.t.state==='active')&&days(x.t)<0).length]})}
 }
 function reportFilters(people) {
  const courses=reportable(), courseIds=new Set(courses.map(c=>c.id)), personIds=new Set(people.map(p=>p[0]));
  const departments=depts.filter(dept=>dataScope()!=='department'||leadDepts().includes(dept));
  const tasks=S.tasks.filter(task=>task.state!=='withdrawn'&&courseIds.has(task.course)&&
   (!transient.reportCourse||task.course===transient.reportCourse)&&task.people.some(id=>personIds.has(id)));
  const filters=[
   ['reportDept','报表部门','全部部门',departments.map(dept=>[dept,dept])],
   ['reportCourse','报表课程','全部课程',courses.map(c=>[c.id,c.title])],
   ['reportTask','报表任务','全部任务',tasks.map(task=>[task.id,assignmentTitle(task)+' · '+task.due])]
  ];
  const selects=filters.map(([key,label,placeholder,options])=>`<select aria-label="${label}" data-rfilter="${key}" data-active="${Boolean(transient[key])}">
   ${opt('',transient[key],placeholder)}${options.map(([id,name])=>opt(id,transient[key],name)).join('')}</select>`);
  const selected=filters.map(([key,,,options])=>[key,options.find(([id])=>id===transient[key])?.[1]]);
  selected.push(['date',reportDateLabel()]);
  return `<div class="panel filterbar report-filterbar" role="group" aria-label="报表筛选">
   <div class="report-filter-main">
    <div class="filter-options">${selects[0]}</div>
    ${dateRangeControl('report-range',transient.reportFrom,transient.reportTo)}
    <button type="button" class="btn" data-act="report-toggle-filters" aria-expanded="${!!transient.reportAdvanced}" aria-controls="report-advanced">${ic('filter')}更多筛选</button>
    <div class="report-toolbar-actions">
     ${selected.some(([,label])=>label)?action('重置','reset-report-filters'):''}
     ${btn('导出 Excel','export','download',true)}
    </div>
   </div>
   <div class="filter-options" id="report-advanced" ${transient.reportAdvanced?'':'hidden'}>${selects.slice(1).join('')}</div>
   <p class="footnote report-date-hint">日期按章节最近一次学习记录及任务截止日期筛选。</p>
  </div>${filterTags(selected,'clear-report-filter')}`;
 }

 function reportView(){
  const data=reportData(), report=reportRows(data), tasks=data.metricPairs;
  const page=sliceList('report',report.rows,10);
  const [studyTime,unit]=reportDuration(data.items);
  const stats=[
   ['学习人数',new Set(data.items.filter(i=>i.started).map(i=>i.p[0])).size],
   [data.optionalTask?'任务完成率':'必修完成率',percent(tasks.filter(t=>t.done).length,tasks.length)],
   ['已完成课程人次',data.items.filter(i=>i.pct===100).length],
   ['累计学习时长',studyTime,unit]
  ];
  const departmentRows=[...new Set(data.ps.map(p=>p[2]))].map(dept=>{
   const assigned=tasks.filter(t=>t.p[2]===dept),completed=assigned.filter(t=>t.done).length;
   return {dept,assigned:assigned.length,completed,rate:percent(completed,assigned.length)};
  });
  const deptPage=sliceList('report-depts',departmentRows.filter(row=>row.assigned),8,'个部门');
  const departments=deptPage.items.map(({dept,assigned,completed,rate})=>`<div class="barrow"><span>${esc(dept)}</span>
    <span class="track"><i style="width:${assigned?100*completed/assigned:0}%"></i></span>
    <b>${rate}</b></div>`).join('');
  const rows=page.items.map(row=>`<tr role="row">${row.map((value,i)=>{
   const text=String(value);
   return listCell(i?report.heads[i]:'',esc(value),text.length>18?`title="${esc(value)}"`:'');
  }).join('')}</tr>`).join('');
  return cardHead('学习报表','汇总当前可见范围内的学习记录和任务完成情况。')+`
   ${reportFilters(data.ps)}
   <div class="stats">${stats.map(([label,value,unit])=>`<div class="stat"><small>${label}</small><strong>${value}${unit?` <span class="report-stat-unit">${unit}</span>`:''}</strong></div>`).join('')}</div>
   <div class="report-body">
    <section class="panel pad report-dept-panel">
     <h2>${data.optionalTask?'部门任务完成率':'部门必修任务完成率'}</h2>
     <div class="report-dept-bars">${departments||'<p class="footnote">当前筛选范围内没有已指派的任务。</p>'}</div>
     ${deptPage.footer}
     ${departments?'<p class="footnote">按指派人次统计。同一人参加多项任务时按任务分别计数。</p>':''}
    </section>
    <section class="panel pad report-detail-panel">
     <div class="tabbar report-detail-tabs" role="group" aria-label="报表明细">
      ${['部门汇总','课程明细','人员明细','章节明细'].map(tab=>`<button type="button" class="tab ${tab===transient.report?'sel':''}" data-act="report-tab" data-val="${tab}" aria-pressed="${tab===transient.report}">${tab}</button>`).join('')}
     </div>
     ${rows?table(report.heads,rows,'mobile-report')+page.footer:empty('当前筛选范围没有学习记录。')}
    </section>
   </div>`;
 }

