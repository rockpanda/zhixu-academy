function currentProfile() {
 return connected?.user.profile || S.personalProfile || {revision:0, phone:'', employeeNo:''};
}

function accountAvatar() {
 const profile=currentProfile();
 const src=connected && profile.hasAvatar ? '/api/profile-avatar?v='+profile.revision : profile.preview;
 return src ? `<img src="${esc(src)}" alt="">` : initial;
}

function profileView() {
 const profile=currentProfile();
 const identity=[
  ['登录账号',connected?.user.id||'演示账号'],['所属部门',myDept],['账号角色',roleLabel()]
 ];
 if(!connected)identity.push(['已完成课程',S.courses.filter(c=>visible(c)&&progress(c)===100).length+' 门']);
 return cardHead('个人设置','')+`<div class="profile-layout">
  <form class="panel pad profile-form" id="profile-form" aria-labelledby="profile-heading">
   <h2 id="profile-heading">个人资料</h2>
   <div class="profile-photo">
    <span class="avatar profile-large" id="photo-preview">${accountAvatar()}</span>
    <div class="profile-person"><strong>${esc(displayName)}</strong>
     <small>JPG、PNG 或 WebP，最多 5 MB</small>
    </div>
    <div class="actions profile-photo-actions">
     <button type="button" class="btn" id="pick-photo">更换头像</button>
     <button type="button" class="linkbtn" id="remove-photo" ${profile.hasAvatar||profile.preview?'':'hidden'}>恢复默认</button>
    </div>
    <input type="file" accept="image/jpeg,image/png,image/webp" id="photo-file" hidden>
   </div>
   <div class="formgrid">
    <label class="field">手机号<input type="tel" name="phone" autocomplete="tel" inputmode="numeric" maxlength="11" placeholder="请输入 11 位手机号" value="${esc(profile.phone)}"></label>
    <label class="field">工号<input name="employeeNo" maxlength="32" placeholder="请输入工号" value="${esc(profile.employeeNo)}"></label>
   </div>
   <div class="profile-save"><span id="profile-feedback" role="status"></span><button class="btn primary" type="submit" disabled>保存修改</button></div>
  </form>
  <section class="panel pad profile-identity" aria-labelledby="profile-account-heading">
   <h2 id="profile-account-heading">账号信息</h2>
   <dl>${identity.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
   ${connected?`<div class="actions profile-account-actions"><a class="btn" href="/change-password">${ic('shield')}修改密码</a>${btn('退出登录','logout','logout')}</div>`:
    `<label class="field">演示角色<select id="role-select">${roles.map(v=>opt(v,S.role)).join('')}</select></label>`}
  </section>
  ${connected?.user.wechatNotices?wechatNoticeCard():''}
 </div>`;
}

function mountProfile(main) {
 const notices=main.querySelector('.profile-wechat');
 if(notices)mountWechatNotices(notices);
 const form=main.querySelector('#profile-form');
 let profile=currentProfile();
 const file=form.querySelector('#photo-file'), remove=form.querySelector('#remove-photo');
 const preview=form.querySelector('#photo-preview'), submit=form.querySelector('[type=submit]');
 const status=form.querySelector('[role=status]');
 let avatar, reading=false, saving=false;
 function sync() {
  const changed=avatar!==undefined || form.elements.phone.value.trim()!==(profile.phone||'') ||
    form.elements.employeeNo.value.trim()!==(profile.employeeNo||'');
  form.toggleAttribute('data-dirty', changed || reading || saving);
  submit.disabled=!changed || reading || saving;
 }
 form.addEventListener('input',event=>{
  status.textContent='';
  event.target.removeAttribute('aria-invalid');
  event.target.removeAttribute('aria-errormessage');
  sync();
 });
 form.querySelector('#pick-photo').onclick=()=>file.click();
 remove.onclick=()=>{
  avatar=profile.hasAvatar||profile.preview?null:undefined;
  preview.innerHTML=initial;
  remove.hidden=true;
  file.value='';
  status.textContent='';sync();
 };
 file.onchange=async()=>{
  const imageFile=file.files[0];if(!imageFile)return;
  let url;
  const picker=form.querySelector('#pick-photo');
  reading=true;picker.disabled=remove.disabled=true;sync();
  try{
   if(imageFile.size>5*1024*1024||!['image/jpeg','image/png','image/webp'].includes(imageFile.type))throw Error('请选择 5 MB 以内的 JPG、PNG 或 WebP 图片。');
   const image=new Image();
   url=URL.createObjectURL(imageFile);image.src=url;await image.decode();
   const size=Math.min(image.naturalWidth,image.naturalHeight);
   const canvas=document.createElement('canvas');canvas.width=canvas.height=192;
   const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,192,192);
   ctx.drawImage(image,(image.naturalWidth-size)/2,(image.naturalHeight-size)/2,size,size,0,0,192,192);
   const data=canvas.toDataURL('image/jpeg',.85);
   avatar=data.split(',')[1];const thumb=new Image();thumb.alt='';thumb.src=data;preview.replaceChildren(thumb);
   remove.hidden=false;status.textContent='头像已选，保存后生效。';
  }catch(error){status.textContent=error.name==='EncodingError'?'图片无法读取，请重新选择。':error.message}
  finally{if(url)URL.revokeObjectURL(url);reading=false;picker.disabled=remove.disabled=false;file.value='';sync()}
 };
 form.onsubmit=async event=>{
  event.preventDefault();if(submit.disabled)return;
  const phone=form.elements.phone.value.trim(), employeeNo=form.elements.employeeNo.value.trim();
  const invalidPhone=phone&&!/^1[3-9]\d{9}$/.test(phone);
  const invalidNumber=employeeNo&&!/^[A-Za-z0-9_-]{1,32}$/.test(employeeNo);
  if(invalidPhone||invalidNumber){
   const input=invalidPhone?form.elements.phone:form.elements.employeeNo;
   status.textContent=invalidPhone?'请填写 11 位国内手机号。':'工号可使用字母、数字、下划线和连字符。';
   input.setAttribute('aria-invalid','true');
   input.setAttribute('aria-errormessage',status.id);
   input.focus();return;
  }
  saving=true;sync();form.inert=true;status.textContent='正在保存…';
  try{
   if(connected){connected.user.profile=await post('profile',{phone,employeeNo,avatar,revision:profile.revision})}
   else{
    S.personalProfile={phone,employeeNo,revision:profile.revision+1,
     preview:avatar===undefined?profile.preview:avatar?'data:image/jpeg;base64,'+avatar:''};
    save();
   }
   profile=currentProfile();avatar=undefined;
   if(form.isConnected){
    form.elements.phone.value=profile.phone||'';
    form.elements.employeeNo.value=profile.employeeNo||'';
    remove.hidden=!profile.hasAvatar&&!profile.preview;
    const avatarMarkup=accountAvatar();
    for(const element of document.querySelectorAll('.topavatar,.user-box .avatar,#photo-preview'))element.innerHTML=avatarMarkup;
    status.textContent='个人资料已保存';
   }
  }catch(error){status.textContent=error.message}
  finally{saving=false;form.inert=false;sync()}
 };
}

// Inline setup keeps the QR scan, verification and delivery status in one place.
function wechatNoticeCard() {
 return `<section class="panel pad profile-wechat" aria-labelledby="wechat-notice-heading">
   <div class="profile-wechat-head">
    <div class="profile-wechat-copy">
     <div class="profile-wechat-title"><h2 id="wechat-notice-heading">微信提醒</h2>
      <span class="chip neutral" id="wechat-state">正在读取</span>
     </div>
     <p class="muted">接收学习任务指派、到期和催办提醒。</p>
    </div>
    <div id="wechat-actions" class="actions"></div>
   </div>
   <div id="wechat-setup" class="wechat-setup" hidden>
    <img width="184" height="184" alt="微信连接二维码">
    <div><p id="wechat-scan-hint">打开微信，扫码并确认连接。</p>
     <form id="wechat-pin" hidden>
      <label class="field">微信验证码<input name="pin" inputmode="numeric" autocomplete="one-time-code" maxlength="12" pattern="[0-9]{1,12}" required></label>
      <button class="btn primary" type="submit">验证</button>
     </form>
     <button class="linkbtn" type="button" id="wechat-cancel">收起二维码</button>
    </div>
   </div>
   <p class="muted" id="wechat-feedback" role="status" aria-live="polite"></p>
  </section>`;
}

function mountWechatNotices(root) {
 const actions=root.querySelector('#wechat-actions'), setup=root.querySelector('#wechat-setup');
 const label=root.querySelector('#wechat-state'), feedback=root.querySelector('#wechat-feedback');
 const pinForm=root.querySelector('#wechat-pin'), scanHint=root.querySelector('#wechat-scan-hint');
 const scanImage=setup.querySelector('img');
 let attempt='', pollTimer, refreshTimer, locked=false, disconnecting=false, state='unbound';
 let verification='', qrExpires=0;
 const states={unbound:'未连接','needs-message':'待激活',ready:'已连接',expired:'连接已失效'};
 const outcomes={pending:'已排队',sending:'发送中',accepted:'微信已接收',rejected:'微信拒绝接收',expired:'连接已失效',unknown:'发送结果待确认'};
 const button=(title,handler,style='btn')=>{
  const el=document.createElement('button');
  el.type='button';el.className=style;el.textContent=title;el.onclick=handler;el.disabled=locked;
  return el;
 };
 function closeSetup(){
  clearTimeout(pollTimer);
  attempt='';setup.hidden=true;scanImage.removeAttribute('src');
  pinForm.hidden=true;pinForm.reset();verification='';
 }
 async function perform(action){
  if(locked)return;
  locked=true;
  for(const el of root.querySelectorAll('button'))el.disabled=true;
  try{await action()}
  catch(error){if(root.isConnected)feedback.textContent=error.message}
  finally{locked=false;for(const el of root.querySelectorAll('button'))el.disabled=false}
 }
 function renderStatus(info,showLast=true){
  if(!root.isConnected)return;
  state=info.state;
  label.textContent=attempt?'待扫码':(states[state]||'连接状态未知');
  label.className='chip '+(state==='ready'?'success':state==='needs-message'||state==='expired'||attempt?'amber':'neutral');
  const controls=[];
  if(state==='unbound'||state==='expired'){
   if(!attempt)controls.push(button(state==='expired'?'重新连接':'扫码连接',startBind,'btn primary'));
  }
  if(state==='ready')controls.push(button('发送测试',()=>perform(async()=>{
   const result=await post('wechat/test',{});
   renderStatus(result);
   feedback.textContent='测试消息已排队。';
   scheduleRefresh(2500);
  })));
  if(state!=='unbound'&&state!=='expired'){
   if(disconnecting){
    controls.push(button('确认断开',()=>perform(async()=>{
     await post('wechat/disconnect',{});
     disconnecting=false;
     renderStatus({state:'unbound'});
     toast('已断开微信连接');
    })),button('取消',()=>{disconnecting=false;void refresh()},'linkbtn'));
   }else{
    controls.push(button('断开连接',()=>{
     disconnecting=true;renderStatus({state},false);
     feedback.textContent='断开后，学习任务提醒会继续出现在站内。';
    },'linkbtn'));
   }
  }
  actions.replaceChildren(...controls);
  if(state==='needs-message')feedback.textContent='请用本人微信给 ClawBot 发一条单聊消息，连接就绪后可发送测试。';
  else if(state==='expired')feedback.textContent='请重新扫码，恢复微信提醒。';
  else if(showLast&&info.last&&outcomes[info.last.state])feedback.textContent='最近一条提醒 · '+outcomes[info.last.state];
  else if(showLast)feedback.textContent='';
  if(state==='needs-message'||['pending','sending'].includes(info.last?.state))scheduleRefresh(4000);
 }
 function scheduleRefresh(delay){
  clearTimeout(refreshTimer);
  refreshTimer=setTimeout(()=>{if(root.isConnected&&!attempt&&!disconnecting)void refresh()},delay);
 }
 async function refresh(){
  try{renderStatus(await requestJson('/api/wechat/status'))}
  catch(error){
   if(root.isConnected){
    feedback.textContent=error.message;
    actions.replaceChildren(button('重新读取',()=>void refresh()));
   }
  }
 }
 function startBind(){
  void perform(async()=>{
   const result=await post('wechat/bind',{});
   if(!root.isConnected)return;
   attempt=result.id;qrExpires=Date.now()+300000;scanHint.textContent='用本人微信扫码并确认连接。';
   feedback.textContent='';scanImage.src=result.image;setup.hidden=false;
   renderStatus({state},false);
   feedback.textContent='';
   void pollQr();
  });
 }
 async function pollQr(){
  const id=attempt;if(!id||!root.isConnected)return;
  if(Date.now()>=qrExpires){
   closeSetup();renderStatus({state},false);
   feedback.textContent='二维码已过期，请重新生成。';return;
  }
  try{
   const result=await post('wechat/poll',{id,pin:verification});
   if(id!==attempt||!root.isConnected)return;
   if(result.status==='confirmed'){
    closeSetup();
    renderStatus({state:'needs-message'});
    return;
   }
   if(result.status==='expired'||result.status==='already-bound'){
    closeSetup();renderStatus({state},false);
    feedback.textContent=result.status==='expired'?'二维码已过期，请重新生成。':'微信已绑定。请核对现有 ClawBot 连接后重试。';
    return;
   }
   if(result.status==='pin'){
    verification='';pinForm.hidden=false;pinForm.elements.pin.focus();
    scanHint.textContent='请输入微信在手机上显示的验证码。';return;
   }
   if(result.status==='scanned'){
    verification='';pinForm.hidden=true;
    scanHint.textContent='已扫码，请在微信里确认连接。';
   }
  }catch(error){
   if(id!==attempt||!root.isConnected)return;
   feedback.textContent=error.message;
  }
  pollTimer=setTimeout(pollQr,2500);
 }
 root.querySelector('#wechat-cancel').onclick=()=>{closeSetup();renderStatus({state});feedback.textContent=''};
 pinForm.onsubmit=event=>{
  event.preventDefault();
  verification=pinForm.elements.pin.value;
  pinForm.hidden=true;void pollQr();
 };
 void refresh();
}
