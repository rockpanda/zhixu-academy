 const accountStates = {active:'启用', disabled:'停用', removed:'已删除'};
 const permissionOptions = [
  ['course.edit', '编辑课程', '新建、修改课程和上传视频、PPT 课件'],
  ['course.publish', '发布与上下架', '审核、发布、下架及重新上架课程'],
  ['task.assign', '指派与催办', '创建必修任务、查看任务进度及催办'],
  ['report.view', '查看与导出报表', '查看授权范围内的学习记录和完成率']
 ];
 const accountScopeOptions = [
  ['all', '全公司'],
  ['department', '管辖部门'],
  ['own', '本人范围']
 ];
 const roleNotes = {
  '超级管理员': '管理全校区的账号、部门、课程、任务和系统设置。',
  '培训管理员': '面向全公司安排培训，可以维护课程、指派任务、查看报表和发布公告。',
  '部门管理员': '管理所辖部门的课程、任务和报表。管辖哪些部门，在用户管理里勾选，可以跨部门。',
  '普通用户': '所有账号都有的学习身份。没有其他角色时，账号显示为普通用户。',
  '审计只读': '查看和导出学习报表。默认不能修改课程、任务或账号。'
 };
 let accountFilters = {};
 function usersView() {
  const {query='', role='', dept='', status='current'} = accountFilters;
  const users = S.accounts.filter(u =>
   (!role || (role==='普通用户'?(u.roles||[u.role]).every(item=>item==='普通用户'):(u.roles||[u.role]).includes(role))) && (!dept || u.dept===dept) &&
   (!status || (status==='current' ? u.status!=='removed' : u.status===status)) &&
   (!query.trim() || [u.name,u.id,u.jobTitle||''].some(value=>value.toLowerCase().includes(query.trim().toLowerCase())))
  );
  const page = sliceList('users',users,12,'人');
  const deptChoices=[['', '所属部门'],...depts.map(d=>[d,d])];
  const roleChoices=[['', '角色'],...S.rolePolicies.map(p=>[p.role,p.role])];
  const statusChoices=[['current','未删除'],['','全部状态'],...Object.entries(accountStates)];
  const statusLabel=status==='current'?'未删除':status===''?'全部状态':(accountStates[status]||'状态');
  const rows = page.items.map(u => {
   const self = u.id === connected.user.id;
   const removed = u.status === 'removed';
   const id = `data-id="${esc(u.id)}"`;
   const toggle = u.status === 'active' ? '停用' : removed ? '恢复' : '启用';
   const toggleIcon = u.status === 'active' ? 'ban' : 'check';
   const items = removed ? (self?'':btn(toggle,'account-toggle',toggleIcon,false,id)) : [
    btn('编辑','account-edit','edit',false,id),
    canAssign()&&!self&&u.status==='active'?btn('指派入职包','onboarding-user','book',false,id):'',
    S.accountPassword && !self ? btn('重置密码','account-password','shield',false,id) : '',
    self ? '' : btn(toggle,'account-toggle',toggleIcon,false,id),
    self ? '' : btn('删除','account-remove','trash',false,`${id} data-danger`)
   ].join('');
   const name=`<strong>${esc(u.name)}</strong>${self?' <small class="meta">当前账号</small>':''}
    <small class="account-id">${esc(u.id)}</small>`;
   const department=esc(u.dept)+(u.jobTitle?`<small class="account-id">${esc(u.jobTitle)}</small>`:'')+((u.roles||[]).some(departmentScopedRole)?
     `<small class="account-id">管辖 ${esc((u.managedDepts||[u.dept]).join('、'))}</small>`:'');
   return `<tr role="row">
    ${listCell('',name)}${listCell('所属部门',department)}
    ${listCell('角色',esc(shownRoles(u.roles||[u.role]).join('、')))}
    ${listCell('',chip(accountStates[u.status],u.status==='active'?'success':u.status==='disabled'?'amber':'neutral'))}
    ${listCell('',rowActions(u.name,items))}
   </tr>`;
  }).join('');
  const body=rows||'<tr><td class="list-none" colspan="5">没有符合条件的用户。</td></tr>';
  const list=table(['姓名 / 账号','所属部门','角色','状态','操作'],body,'mobile-accounts')
   .replace('<th>所属部门</th>',`<th>${headFilter('account-head-filter','dept',dept,deptChoices,dept||'所属部门',Boolean(dept))}</th>`)
   .replace('<th>角色</th>',`<th>${headFilter('account-head-filter','role',role,roleChoices,role||'角色',Boolean(role))}</th>`)
   .replace('<th>状态</th>',`<th>${headFilter('account-head-filter','status',status,statusChoices,statusLabel,status!=='current')}</th>`);
  return cardHead('用户管理', '维护账号、部门归属与角色。') +
   `<section class="panel pad accounts-panel list-panel">
    ${sectionHead(`用户列表 <span class="count">${users.length}</span>`)}
    <div class="list-toolbar-actions">
     ${uiSearch({cls:'list-search',name:'query',value:query,placeholder:'搜索姓名、账号或岗位',label:'搜索姓名、账号或岗位'})}
     ${btn('新增用户','account-add','plus',true)}
    </div>
    <div class="list-table">${list}${page.footer}</div>
   </section>`;
 }

 const passwordHint='至少 8 位，包含大写字母、小写字母和特殊字符（如 !、@、#）。';

 function editAccount(user) {
  const self = user?.id === connected.user.id;
  const departmentOptions = depts.map(dept => opt(dept,user?.dept??myDept)).join('');
  modal(user ? '编辑用户' : '新增用户', `<form id="account-form">
   <div class="formgrid">
    <label class="field">登录账号<input name="id" maxlength="80" pattern="[a-zA-Z0-9_\\-]{1,80}" value="${esc(user?.id)}" autocomplete="off" ${user?'readonly':'required autofocus'}></label>
    <label class="field">姓名<input name="name" maxlength="30" required value="${esc(user?.name)}" ${user?'autofocus':''}></label>
    <label class="field">所属部门<select name="dept" required>${departmentOptions}</select></label>
    <label class="field">岗位<input name="jobTitle" maxlength="40" value="${esc(user?.jobTitle)}" placeholder="用于按岗位指派"></label>
   </div>
   <fieldset class="permission-options choice-grid">
    <legend>角色</legend>
    <p class="footnote">可以同时担任多个角色。无论担任什么角色，都可以学习。</p>
    <input type="hidden" name="roles" value="普通用户">
    <div class="choice-grid-options">
    ${S.rolePolicies.filter(policy=>policy.role!=='普通用户').map(policy=>{
     const locked=self&&policy.role==='超级管理员';
     const selected=new Set(user?.roles||[user?.role||'普通用户']);
     const on=selected.has(policy.role);
     return locked
      ? `<label class="permission-option"><input type="checkbox" checked disabled><input type="hidden" name="roles" value="${esc(policy.role)}"><span><strong>${esc(policy.role)}</strong></span></label>`
      : `<label class="permission-option"><input type="checkbox" name="roles" value="${esc(policy.role)}" ${on?'checked':''}><span><strong>${esc(policy.role)}</strong></span></label>`;
    }).join('')}
    </div>
   </fieldset>
   <fieldset class="permission-options choice-grid" id="managed-depts">
    <legend>管辖部门</legend>
    <p class="footnote">可以同时管理多个部门，不限于所属部门。</p>
    <div class="choice-grid-options">
    ${depts.map(dept=>{
     const chosen=new Set((user?.managedDepts?.length?user.managedDepts:[user?.dept||myDept]).filter(Boolean));
     return `<label class="permission-option"><input type="checkbox" name="managedDepts" value="${esc(dept)}" ${chosen.has(dept)?'checked':''}><span><strong>${esc(dept)}</strong></span></label>`;
    }).join('')}
    </div>
   </fieldset>
   ${user?'':`<div class="field">
    <label for="initial-password">初始密码</label>
    <div class="account-password-input">
     <input id="initial-password" name="password" type="password" minlength="8" maxlength="128" autocomplete="new-password"
       aria-describedby="initial-password-hint" required>
     <button type="button" class="linkbtn" data-act="account-password-visibility" aria-controls="initial-password" aria-label="显示初始密码">显示</button>
    </div>
    <small id="initial-password-hint">${passwordHint}</small>
   </div>`}
   ${user?`<input type="hidden" name="revision" value="${user.revision}">`:''}
   <p class="error" role="alert" hidden></p>
   <div class="actions account-form-actions">${btn('取消','close')}<button type="submit" class="btn primary">${user?'保存修改':'创建账号'}</button></div>
  </form>`);
  syncManagedDepts(dlg.querySelector('#account-form'));
 }

 function departmentScopedRole(role){
  const policy=(S.rolePolicies||[]).find(item=>item.role===role);
  return policy?policy.scope==='department':role==='部门管理员';
 }
 function syncManagedDepts(form){
  const box=form?.querySelector('#managed-depts');
  if(!box)return;
  const lead=[...form.querySelectorAll('input[name=roles]')].some(input=>(input.checked||input.type==='hidden')&&departmentScopedRole(input.value));
  box.hidden=!lead;
 }

 function changeAccountPassword(user) {
  modal('重置密码', `<form id="account-password-form">
   <p class="meta">${esc(user.name)} · ${esc(user.id)}</p>
   <input type="hidden" name="id" value="${esc(user.id)}">
   <input type="hidden" name="revision" value="${user.revision}">
   <label class="field">新密码<input name="password" type="password" minlength="8" maxlength="128"
    autocomplete="new-password" aria-describedby="new-password-hint" required autofocus></label>
   <p class="footnote" id="new-password-hint">${passwordHint}</p>
   <label class="field">确认密码<input name="confirmPassword" type="password" minlength="8" maxlength="128" autocomplete="new-password" required></label>
   <p class="footnote">保存后该账号的所有会话将失效。下次使用临时密码登录时需设置新密码。</p>
   <p class="error" role="alert" hidden></p>
   <div class="actions account-form-actions">${btn('取消','close')}<button type="submit" class="btn primary">保存密码</button></div>
  </form>`);
 }

 function changeAccountStatus(user, status) {
  const label = {active:user.status==='removed'?'恢复':'启用',disabled:'停用',removed:'删除'}[status];
  const details = {
   active:'账号可以使用现有密码登录。',
   disabled:'账号将退出登录，课程、任务与学习记录会保留。',
   removed:'账号将退出登录，课程、任务与学习记录会保留。可在「已删除」筛选中恢复。'
  };
  modal(label+'账号', `<form id="account-status-form">
   ${confirmationImpact(user.name+' · '+user.id,details[status])}
   <input type="hidden" name="id" value="${esc(user.id)}">
   <input type="hidden" name="revision" value="${user.revision}">
   <input type="hidden" name="status" value="${status}">
   <p class="error" role="alert" hidden></p>
   <div class="actions account-form-actions">${btn('取消','close')}<button type="submit" class="btn ${status==='removed'?'danger':'primary'}">确认${label}</button></div>
  </form>`);
 }

 function rolesView(role) {
  const policy = S.rolePolicies.find(p=>p.role===role) ?? S.rolePolicies[0];
  const fixed = policy.role === '超级管理员';
  return cardHead('角色权限','配置各角色可操作的功能与数据范围。普通用户是所有人的学习身份。') +
   `<div class="role-settings">
    <nav class="panel role-list" aria-label="选择角色">
     ${S.rolePolicies.map(p=>`<a href="${href('roles',p.role)}" class="role-link" ${p===policy?'aria-current="page"':''}>
      ${ic('shield')}<span>${esc(p.role)}</span>${ic('chevr')}</a>`).join('')}
    </nav>
    <section class="panel pad" aria-label="${esc(policy.role)}权限">
     ${sectionHead(esc(policy.role), fixed?chip('固定权限','neutral'):'')}
     <form id="role-form">
      <input type="hidden" name="role" value="${esc(policy.role)}">
      <input type="hidden" name="revision" value="${policy.revision}">
      <p class="footnote">${esc(roleNotes[policy.role]||'')}</p>
      <label class="field">数据范围<select name="scope" ${fixed?'disabled':''}>
       ${accountScopeOptions.map(([value,label])=>opt(value,policy.scope,label)).join('')}
      </select></label>
      ${fixed?'':`<p class="footnote">数据范围只作用于这个角色，不会放大同一账号上的其他角色。管辖部门按用户管理里勾选的部门计算。</p>`}
      <fieldset class="permission-options" ${fixed?'disabled':''}>
       <legend>功能权限</legend>
       ${permissionOptions.map(([value,label,detail])=>`<label class="permission-option">
        <input type="checkbox" name="permissions" value="${value}" ${policy.permissions.includes(value)?'checked':''}>
        <span><strong>${label}</strong><small>${detail}</small></span>
       </label>`).join('')}
       ${fixed?`<label class="permission-option"><input type="checkbox" checked disabled><span><strong>管理用户与角色</strong><small>维护账号和配置角色权限</small></span></label>`:''}
      </fieldset>
      ${fixed?'':'<p class="error" role="alert" hidden></p><div class="actions account-form-actions"><button type="submit" class="btn primary">保存权限</button></div>'}
     </form>
    </section>
   </div>`;
 }


 function loginCopyView() {
  const copy = S.loginCopy;
  const fields = [
   ['siteTitle','平台标题',32],
   ['formTitle','登录标题',40],
   ['message','登录提示或寄语',160]
  ];

   const imageInput = 'image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp';
   const sceneCard = (name, title, note, custom, preview) => `<section class="login-asset-card">
    ${preview.src?`<button type="button" class="login-scene-frame" data-act="login-scene-preview" aria-label="预览${esc(title)}" data-title="${esc(title)}" data-src="${esc(preview.src)}">${preview.html}</button>`:`<div class="login-scene-frame">${preview.html}</div>`}
    <div>
     <h3>${title}</h3>
     <p class="footnote">${note}支持 PNG、JPG、WebP，最大 1 MB。${preview.src?'点击图片可以看全图。':''}</p>
     <label class="btn">选择图片<input type="file" name="${name}File" accept="${imageInput}" hidden></label>
     ${custom?`<label class="check"><input name="reset${name[0].toUpperCase()}${name.slice(1)}" type="checkbox">恢复默认</label>`:''}
    </div>
   </section>`;
   const logoControls = Object.hasOwn(copy,'hasLogo')?`<div class="login-asset-grid">
    ${sceneCard('logo','登录页 Logo','显示在登录卡片和登录后的左上角。',copy.hasLogo,{
      src:copy.hasLogo?`/login-logo?v=${copy.revision}`:'',
      html:copy.hasLogo?`<img src="/login-logo?v=${copy.revision}" alt="">`:'<span class="login-scene-empty">默认标识</span>'
    })}
    ${sceneCard('panel','左侧图片','登录卡片左侧的大图。',copy.hasPanel,{
      src:`/login-panel.jpg?v=${copy.revision}`,
      html:`<img src="/login-panel.jpg?v=${copy.revision}" alt="">`
    })}
    ${sceneCard('backdrop','背景图片','登录页整页背景。',copy.hasBackdrop,{
      src:`/login-bg.jpg?v=${copy.revision}`,
      html:`<img src="/login-bg.jpg?v=${copy.revision}" alt="">`
    })}
   </div>`:'';
  return panel('登录页', `<form id="login-copy-form">
     <input type="hidden" name="revision" value="${copy.revision}">
     ${fields.map(([key,label,limit])=>`<label class="field">${label}
      <input name="${key}" value="${esc(copy[key])}" maxlength="${limit}" ${key==='formTitle'?'':'required'}>
     </label>${key==='formTitle'?'<p class="footnote">可以留空。留空后登录页不显示这一行。</p>':''}`).join('')}
${logoControls}
     <p class="error" role="alert" hidden></p>
     <div class="actions account-form-actions"><a class="btn" href="/login" target="_blank" rel="noopener">查看登录页</a><button type="submit" class="btn primary">保存设置</button></div>
    </form>`);
 }

 if (connected) {
  document.addEventListener('click', e => {
   const preview = e.target.closest('[data-act="login-scene-preview"]');
   if (preview?.dataset.src) {
    e.preventDefault();
    modal(preview.dataset.title, `<img class="login-scene-full" src="${esc(preview.dataset.src)}" alt="">`);
    return;
   }
   const button = e.target.closest('[data-act^="account-"]');
   if (!button || !canManageUsers()) return;
   e.preventDefault();
   const {act,id} = button.dataset;
   if (act==='account-add') return editAccount();
   if (act==='account-password-visibility') {
    const input=button.form.elements.namedItem('password');
    const revealed=input.type==='password';
    input.type=revealed?'text':'password';
    button.textContent=revealed?'隐藏':'显示';
    button.setAttribute('aria-label',button.textContent+'初始密码');
    return;
   }
   const user = S.accounts.find(item=>item.id===id);
   if (!user) return;
   if (act==='account-edit') editAccount(user);
   if (act==='account-password') changeAccountPassword(user);
   if (act==='account-remove') changeAccountStatus(user,'removed');
   if (act==='account-toggle') changeAccountStatus(user,user.status==='active'?'disabled':'active');
  });
  document.addEventListener('change', e => {
   const form=e.target.closest('#account-form');
   if(form&&e.target.name==='roles')syncManagedDepts(form);
   if(e.target.classList.contains('account-head-filter')){
    accountFilters={...accountFilters,[e.target.name]:e.target.value};
    listPages.delete('users');
    render();
   }
  });
  const applyAccountSearch = input => {
   const caret=input.selectionStart;
   accountFilters={...accountFilters,query:input.value};
   listPages.delete('users');
   render();
   const next=document.querySelector('.accounts-panel .list-search input');
   if(!next)return;
   next.focus();
   const pos=Math.min(caret??next.value.length,next.value.length);
   next.setSelectionRange(pos,pos);
  };
  document.addEventListener('input', e => {
   const input=e.target.closest('.accounts-panel .list-search input');
   if(!input||e.isComposing)return;
   applyAccountSearch(input);
  });
  document.addEventListener('compositionend', e => {
   const input=e.target.closest('.accounts-panel .list-search input');
   if(input)applyAccountSearch(input);
  });
  document.addEventListener('input', e => {
   const form = e.target.closest('#role-form, #login-copy-form');
   if (form) form.dataset.dirty = '';
  });
  document.addEventListener('submit', async e => {
   const form = e.target;
   // The login account input is named "id" and shadows the form's id property.
   const formId = form.getAttribute('id');
   if (!['account-form','account-password-form','account-status-form','role-form','login-copy-form'].includes(formId)) return;
   e.preventDefault();
   e.stopImmediatePropagation();
   if (!canManageUsers() || form.dataset.saving) return;
   const fields = new FormData(form);
   const values = Object.fromEntries(fields);
   if (values.revision) values.revision = Number(values.revision);
   const policy = formId==='role-form';
   const loginCopy = formId==='login-copy-form';
   const password = formId==='account-password-form';
   if (policy) values.permissions = fields.getAll('permissions');
   if (formId==='account-form') {
    values.roles = fields.getAll('roles');
    if (!dlg.querySelector('#managed-depts')?.hidden) values.managedDepts = fields.getAll('managedDepts');
   }
   const submit = form.querySelector('button[type=submit]');
   if (!submit || submit.disabled) return;
   const error = form.querySelector('.error');
   error.hidden = true;
   if (password && values.password !== values.confirmPassword) {
    error.textContent = '两次填写的密码不一致。';
    error.hidden = false;
    return;
   }
   if (password) delete values.confirmPassword;
   const submitLabel = submit.textContent;
   form.dataset.saving = '1';
   submit.disabled = true;
   submit.textContent = '正在提交…';
   try {
    if(loginCopy) {
     const readImage=file=>new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(String(reader.result).split(',',2)[1]);
      reader.onerror=()=>reject(Error('无法读取图片，请重新选择。'));
      reader.readAsDataURL(file);
     });
     for(const [name,label] of [['logo','Logo'],['panel','左侧图片'],['backdrop','背景图片']]) {
      const action=name+'Action', file=values[name+'File'];
      const reset=values['reset'+name[0].toUpperCase()+name.slice(1)];
      delete values[name+'File'];
      delete values['reset'+name[0].toUpperCase()+name.slice(1)];
      if(file?.name) {
       if(reset)throw Error(`请选择上传新${label}或恢复默认。`);
       if(!file.size||file.size>1024*1024)throw Error(`${label}请选择不超过 1 MB 的图片。`);
       const extension=file.name.split('.').at(-1).toLowerCase();
       values[name+'Mime']={png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',webp:'image/webp'}[extension]||file.type;
       values[action]='upload';
       values[name+'Data']=await readImage(file);
      }else if(reset) values[action]='reset';
     }
    }
    await post(password?'account-password':loginCopy?'login-copy':policy?'role-policy':'account', values);
    if(password && values.id===connected.user.id) {
     location.assign('/login');
     return;
    }
    const success = password?'密码已修改':loginCopy?'登录页已保存':policy?'角色权限已保存':
     formId==='account-status-form'?{active:'账号已启用',disabled:'账号已停用',removed:'账号已删除'}[values.status]:
     values.revision?'账号已更新':'账号已创建';
    try {
     await updateServerView();
    } catch {
     if (dlg.contains(form)) closeModal();
     toast(success+'，请刷新页面查看。');
     return;
    }
    toast(success);
   } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
   } finally {
    submit.disabled = false;
    submit.textContent = submitLabel;
    delete form.dataset.saving;
   }
  }, true);
 }
