async function openOnboardingPacks(user = null, archived = false) {
 const title = user?'为员工指派入职包':'新员工入职包';
 modal(title,'<p class="footnote onboarding-loading" role="status">正在加载入职包…</p>');
 const loading=dlg.querySelector('.onboarding-loading');
 try {
  const data=await requestJson('/api/onboarding-packs');
  if(dlg.open&&loading.isConnected)renderOnboardingPacks(data,user,archived);
 } catch(error) {
  if(dlg.open&&loading.isConnected)loading.textContent=error.message;
 }
}

function renderOnboardingPacks(data, user, archived) {
 const canEdit=data.canManage&&!user;
 const packs=data.packs.filter(pack=>user?pack.usable:pack.archived===archived);
 const page=sliceList('onboarding',packs,6,'个');
 const rows=page.items.map(pack=>{
  const status=pack.archived?chip('已归档','neutral'):pack.usable?'':chip('课程不可用','amber');
  const courses=pack.courses.map(c=>c.title+(c.available?'':'（不可用）')).join('、');
  return `<li class="onboarding-row">
   <div><h3>${esc(pack.title)} ${status}</h3>
    <p class="footnote">${pack.courses.length} 门课 · 默认 ${pack.days} 天</p>
    <p class="footnote onboarding-course-names">${esc(courses)}</p>
   </div>
   <div class="actions" data-pack="${esc(pack.id)}">
    ${pack.usable?'<button type="button" class="btn primary" data-pack-action="assign">使用入职包</button>':''}
    ${canEdit&&!pack.archived?'<button type="button" class="btn" data-pack-action="edit">编辑</button>':''}
    ${canEdit?`<button type="button" class="linkbtn" data-pack-action="archive">${pack.archived?'恢复':'归档'}</button>`:''}
   </div>
  </li>`;
 }).join('');
 modal(user?'为员工指派入职包':'新员工入职包',`<div id="onboarding-packs">
  ${user?`<p class="footnote">指派对象 · ${esc(user.name)}（${esc(user.id)}）</p>`:''}
  ${canEdit?`<div class="actions onboarding-actions">
   <button type="button" class="btn" data-pack-action="toggle">${archived?'查看使用中':'查看已归档'}</button>
   ${archived?'':'<button type="button" class="btn primary" data-pack-action="new">新建入职包</button>'}
  </div>`:''}
  ${rows?`<ul class="onboarding-list">${rows}</ul>${page.footer}`:
   empty(archived?'暂无已归档的入职包。':canEdit?'创建入职包后，可重复指派同一组课程。':'当前没有可用的入职包。')}
 </div>`);
 const root=dlg.querySelector('#onboarding-packs');
 root.addEventListener('click',e=>{
  const button=e.target.closest('button');
  if(!button)return;
  if(button.dataset.act==='list-page'){
   e.stopPropagation();
   listPages.set('onboarding',Number(button.dataset.val));
   renderOnboardingPacks(data,user,archived);
   dlg.querySelector('[aria-current=page]')?.focus();
   return;
  }
  const pack=data.packs.find(item=>item.id===button.closest('[data-pack]')?.dataset.pack);
  switch(button.dataset.packAction){
   case 'toggle':
    listPages.delete('onboarding');
    renderOnboardingPacks(data,user,!archived);
    break;
   case 'assign': openBatchAssignment({pack,personId:user?.id});break;
   case 'new':
   case 'edit': editOnboardingPack(pack);break;
   case 'archive': confirmOnboardingArchive(pack,archived);break;
  }
 });
}

async function editOnboardingPack(pack) {
 const heading=pack?'编辑入职包':'新建入职包';
 modal(heading,'<p class="footnote onboarding-loading" role="status">正在加载课程…</p>');
 const loading=dlg.querySelector('.onboarding-loading');
 let options;
 try {
  options=await requestJson('/api/task-assignment-options');
 } catch(error) {
  if(dlg.open&&loading.isConnected)loading.textContent=error.message;
  return;
 }
 if(!dlg.open||!loading.isConnected)return;
 const selected=pack?.courses.map(c=>c.id)||[];
 const unavailable=(pack?.courses||[]).filter(c=>!options.courses.some(item=>item.id===c.id));
 const choices=assignmentChoices('courses','入职课程',assignmentCourseOptions(options.courses),true,selected);
 modal(heading,`<form id="onboarding-pack-form">
  <div class="formgrid onboarding-fields">
   <label class="field">入职包名称<input name="title" maxlength="80" value="${esc(pack?.title||'')}" required></label>
   <label class="field">默认学习期限（天）<input type="number" name="days" min="1" max="365" value="${pack?.days??7}" required></label>
  </div>
  ${choices}
  ${unavailable.length?`<p class="footnote onboarding-warning">以下课程目前不可用，重新保存时会从入职包中移除。已指派的任务会保留。</p>
   <p class="footnote">${esc(unavailable.map(c=>c.title).join('、'))}</p>`:''}
  <p class="error" role="alert" hidden></p>
  ${uiDialogFooter('<button type="button" class="btn" data-pack-back>返回</button><button type="submit" class="btn primary">保存入职包</button>',{cls:'onboarding-actions'})}
 </form>`);
 const form=dlg.querySelector('#onboarding-pack-form');
 bindAssignmentSearch(form);
 const key=pack?.id||uid();
 bindOnboardingSubmit(form,()=>{
  const fd=new FormData(form);
  return post('onboarding-pack',{id:key,revision:pack?.revision??0,title:fd.get('title'),
   days:Number(fd.get('days')),courses:fd.getAll('courses')});
 },'入职包已保存');
}

function confirmOnboardingArchive(pack,isArchived) {
 const verb=pack.archived?'恢复':'归档';
 modal(verb+'入职包',`<form id="onboarding-status-form">
  ${confirmationImpact(pack.title,pack.archived?'恢复后可以继续使用此入职包。':'归档后将从可指派的入职包中移除，已指派任务会保留。')}
  <p class="error" role="alert" hidden></p>
  ${uiDialogFooter(`<button type="button" class="btn" data-pack-back>返回</button><button type="submit" class="btn primary">确认${verb}</button>`,{cls:'onboarding-actions'})}
 </form>`);
 bindOnboardingSubmit(dlg.querySelector('#onboarding-status-form'),
  ()=>post('onboarding-pack-archive',{id:pack.id,revision:pack.revision,archived:!pack.archived}),
  '入职包已'+verb,isArchived);
}

function bindOnboardingSubmit(form, save, feedback, archived = false) {
 const error=form.querySelector('.error');
 const button=form.querySelector('button[type=submit]');
 form.querySelector('[data-pack-back]').addEventListener('click',()=>openOnboardingPacks(null,archived));
 form.addEventListener('submit',async e=>{
  e.preventDefault();
  if(button.disabled)return;
  button.disabled=true;
  error.hidden=true;
  try {
   await save();
   if(dlg.open&&form.isConnected)await openOnboardingPacks(null,archived);
   toast(feedback);
  } catch(reason) {
   error.textContent=reason.message;
   error.hidden=false;
  } finally {
   button.disabled=false;
  }
 });
}

if(connected)document.addEventListener('click',e=>{
 const button=e.target.closest('[data-act="onboarding-packs"],[data-act="onboarding-user"]');
 if(!button||!canAssign())return;
 if(button.dataset.act==='onboarding-user'){
  const user=S.accounts?.find(item=>item.id===button.dataset.id&&item.status==='active');
  if(!user)return;
  listPages.delete('onboarding');
  return openOnboardingPacks(user);
 }
 listPages.delete('onboarding');
 openOnboardingPacks();
});

// Called after the legacy users page renders when Vue hands off an assignment.
function openOnboardingFromRoute() {
 if (!connected || current()[0] !== 'users' || !canManageUsers() || !canAssign()) return;
 const query = new URLSearchParams(location.hash.split('?')[1] || '');
 const id = query.get('onboarding');
 if (!id) return;
 history.replaceState(null, '', href('users'));
 const user = S.accounts.find(item => item.id === id && item.status === 'active' && item.id !== connected.user.id);
 if (!user) return;
 listPages.delete('onboarding');
 openOnboardingPacks(user);
}
