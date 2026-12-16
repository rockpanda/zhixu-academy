function assignmentChoices(name, label, choices, searchable = false, selected = []) {
 return uiChoiceList({name, legend: label, items: choices, searchable, selected});
}

function assignmentCourseOptions(courses) {
 return courses.map(c => ({id:c.id,label:c.title,detail:c.dept+(c.quiz?' · 有测验':'')}));
}

function bindAssignmentSearch(scope) {
 bindUiChoiceSearch(scope);
}

function assignmentPreviewMarkup(summary) {
 const skipped = summary.courses.some(c => c.duplicate || c.unavailable);
 return `<strong>将指派给 ${summary.people} 人</strong>
  <p>${summary.assignments} 人次 · ${summary.courses.filter(c => c.assigned).length} 门课程</p>
  <ul>${summary.courses.map(c => `<li><span>${esc(c.title)}</span>
   <small>新增 ${c.assigned} 人${c.duplicate ? ` · 重复 ${c.duplicate} 人` : ''}
    ${c.unavailable ? ` · 不可学习 ${c.unavailable} 人` : ''}</small></li>`).join('')}</ul>
  ${skipped ? '<p class="footnote">已有进行中任务和无权学习该课程的人员会跳过。</p>' : ''}`;
}

async function openBatchAssignment({pack, personId} = {}) {
 const heading = pack?'指派入职包':'指派学习任务';
 modal(heading, '<p class="footnote batch-loading" role="status">正在加载课程和人员…</p>');
 const loading = dlg.querySelector('.batch-loading');
 let options;
 try {
  options = await requestJson('/api/task-assignment-options');
 } catch (error) {
  if (dlg.open && loading.isConnected) loading.textContent = error.message;
  return;
 }
 if (!dlg.open || !loading.isConnected) return;
 if (!options.courses.length || !options.people.length) {
  modal(heading, `<p class="footnote">${options.courses.length ? '当前范围没有启用的账号。' : '请先发布一门可指派的课程。'}</p>`);
  return;
 }
 const {courses, people: roster, limits} = options;
 const recipient = roster.find(person=>person.id===personId);
 if ((personId&&!recipient) || (pack&&!pack.courses.every(item=>courses.some(c=>c.id===item.id)))) {
  modal(heading, '<p class="footnote">课程或人员的可指派范围已变化，请返回入职包重新选择。</p>');
  return;
 }
 const coursePicker=pack?uiSurface(`<strong>${esc(pack.title)}</strong>
   <ul>${pack.courses.map(c=>`<li>${esc(c.title)}<input type="hidden" name="courses" value="${esc(c.id)}"></li>`).join('')}</ul>`,{cls:'onboard-pack-courses'})
  :assignmentChoices('courses','课程',assignmentCourseOptions(courses),true);
 const peoplePicker=recipient?uiSurface(`<strong>${esc(recipient.name)}</strong><p class="footnote">${esc(recipient.dept)} · ${esc(recipient.id)}</p>
   <input type="hidden" name="people" value="${esc(recipient.id)}">`,{cls:'onboard-pack-recipient'})
  :assignmentChoices('people','手选人员',roster.map(p=>({
   id:p.id,label:p.name,detail:[p.dept,p.jobTitle].filter(Boolean).join(' · '),keywords:p.id
 })),true);
 const values = key => [...new Set(roster.map(person => person[key]).filter(Boolean))].sort()
  .map(value => ({id:value,label:value}));
 modal(heading, `<form id="batch-assign-form">
  <fieldset class="batch-fields">
   <div class="batch-columns">
    ${coursePicker}
    ${peoplePicker}
   </div>
   ${recipient?'':uiDisclosure('按部门和岗位选人',`<p class="footnote">同时选择部门和岗位时，匹配所选部门内的所选岗位，再合并手选人员。</p>
    <div class="batch-columns">
     ${assignmentChoices('departments','部门',values('dept'),true)}
     ${assignmentChoices('jobs','岗位',values('jobTitle'),true)}
    </div>`,{cls:'batch-audience'})}
   <div class="formgrid batch-rules">
    <label class="field">任务名称<input name="title" maxlength="100" value="${esc(pack?.title || '')}" placeholder="默认使用课程名称"></label>
    <label class="field">截止日期<input type="date" name="due" min="${day()}" value="${day(pack?.days ?? 7)}" required></label>
    <label class="field">完成标准<select name="criterion"><option value="study">完成全部章节</option><option value="quiz">完成全部章节并通过测验</option></select></label>
    <div class="batch-checks">
     ${uiCheck('required','必修任务',{checked:true})}
     ${uiCheck('late','逾期完成仍计入任务',{checked:true})}
    </div>
   </div>
  </fieldset>
  ${uiBanner('',{cls:'batch-preview',hidden:true,attrs:'aria-live="polite"'})}
  <p class="error batch-error" role="alert" hidden></p>
  ${uiDialogFooter(`${pack?'<button class="btn" type="button" data-pack-back>返回</button>':btn('取消','close')}<button class="btn primary" type="button" data-preview>预览人数</button><button class="btn primary" type="submit" disabled hidden>确认指派</button>`,{summaryCls:'batch-selection',cls:'batch-actions'})}
 </form>`);
 const form = dlg.querySelector('#batch-assign-form');
 const fields = form.querySelector('.batch-fields');
 const previewBox = form.querySelector('.batch-preview');
 const error = form.querySelector('.batch-error');
 const previewButton = form.querySelector('[data-preview]');
 const submit = form.querySelector('button[type=submit]');
 const selected = form.querySelector('.batch-selection');
 const audienceSummary = form.querySelector('.batch-audience > summary > span');
 form.querySelector('[data-pack-back]')?.addEventListener('click', () => {
  openOnboardingPacks(recipient ? {id: recipient.id, name: recipient.name} : null);
 });
 let confirmation, pending = false;
 const updateSelection = () => {
  const fd = new FormData(form);
  const chosen = fd.getAll('courses').length;
  const individuals = fd.getAll('people').length;
  const departments = fd.getAll('departments').length;
  const jobs = fd.getAll('jobs').length;
  const audience=individuals+departments+jobs;
  const audienceLabels=[individuals?`手选 ${individuals} 人`:'',departments?`${departments} 个部门`:'',jobs?`${jobs} 个岗位`:''].filter(Boolean);
  selected.textContent = `已选 ${chosen} 门课程 · ${audienceLabels.join('、')||'未选人员'}`;
  if (audienceSummary) {
   const extra = [departments ? `${departments} 个部门` : '', jobs ? `${jobs} 个岗位` : ''].filter(Boolean);
   audienceSummary.textContent = extra.length ? `按部门和岗位选人 · 已选 ${extra.join('、')}` : '按部门和岗位选人';
  }
  previewButton.disabled = !chosen || !audience || chosen > limits.courses;
  if (chosen > limits.courses) {
   error.textContent = `一次最多选择 ${limits.courses} 门课程。`;
   error.hidden = false;
  }
 };
 const clearPreview = () => {
  confirmation = null;
  previewBox.hidden = true;
  submit.disabled = submit.hidden = true;
  previewButton.classList.add('primary');
  error.hidden = true;
  updateSelection();
 };
 const setPending = value => {
  pending = value;
  fields.disabled = value;
  previewButton.disabled = value;
  submit.hidden = !confirmation;
  submit.disabled = value || !confirmation;
  previewButton.classList.toggle('primary',!confirmation);
  if (!value) updateSelection();
 };
 fields.addEventListener('input', e => {
  if (!e.target.matches('input[type=search]')) clearPreview();
 });
 fields.addEventListener('change', e => {
  if (!e.target.matches('input[type=search]')) clearPreview();
 });
 bindAssignmentSearch(fields);
 previewButton.addEventListener('click', async () => {
  if (pending || !form.reportValidity()) return;
  const fd = new FormData(form);
  const data = Object.fromEntries(['title','due','criterion'].map(key => [key,fd.get(key)]));
  for (const key of ['courses','departments','jobs','people']) data[key] = fd.getAll(key);
  for (const key of ['required','late']) data[key] = fd.has(key);
  if (pack) Object.assign(data,{pack:pack.id,packRevision:pack.revision});
  clearPreview();
  setPending(true);
  previewButton.textContent = '正在预览…';
  try {
   const summary = await post('task-assignment-preview', data);
   previewBox.innerHTML = assignmentPreviewMarkup(summary);
   previewBox.hidden = false;
   if (summary.assignments) confirmation = {...data,token:summary.token,id:uid()};
  } catch (reason) {
   error.textContent = reason.message;
   error.hidden = false;
  } finally {
   previewButton.textContent = '预览人数';
   setPending(false);
  }
 });
 form.addEventListener('submit', async e => {
  e.preventDefault();
  if (!confirmation || pending) return;
  error.hidden = true;
  setPending(true);
  submit.textContent = '正在指派…';
  try {
   const result = await post('task-assignment', confirmation);
   confirmation = null;
   if (form.isConnected && dlg.open) closeModal();
   const feedback = `${pack?'入职包已指派 · ':'已指派 '}${result.tasks.length} 项任务 · ${result.people} 人`;
   try {
    await updateServerView();
    toast(feedback);
   } catch {
    toast(feedback + '，刷新页面可查看。');
   }
  } catch (reason) {
   if (reason.status === 409) clearPreview();
   error.textContent = reason.message;
   error.hidden = false;
  } finally {
   submit.textContent = '确认指派';
   setPending(false);
  }
 });
 updateSelection();
 if (recipient) previewButton.click();
}
