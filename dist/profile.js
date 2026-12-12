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
  <section class="panel profile-identity">
   <span class="avatar profile-large">${accountAvatar()}</span><h2>${esc(displayName)}</h2>
   <dl>${identity.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
   ${connected?`<a class="btn" href="/change-password">${ic('shield')}修改密码</a> ${btn('退出登录','logout','user')}`:`<label class="field">演示角色<select id="role-select">${roles.map(v=>opt(v,S.role)).join('')}</select></label>`}
  </section>
  <form class="panel pad profile-form" id="profile-form">
   <h2>个人资料</h2>
   <div class="profile-photo"><span class="avatar profile-large" id="photo-preview">${accountAvatar()}</span>
    <div><div class="actions"><button type="button" class="btn" id="pick-photo">更换头像</button>
    <button type="button" class="linkbtn" id="remove-photo" ${profile.hasAvatar||profile.preview?'':'hidden'}>恢复默认</button></div>
    <small>JPG、PNG 或 WebP，最多 5 MB</small></div>
    <input type="file" accept="image/jpeg,image/png,image/webp" id="photo-file" hidden>
   </div>
   <div class="formgrid"><label class="field">手机号<input type="tel" name="phone" autocomplete="tel" inputmode="numeric" maxlength="11" placeholder="请输入 11 位手机号" value="${esc(profile.phone)}"></label>
   <label class="field">工号<input name="employeeNo" maxlength="32" placeholder="请输入工号" value="${esc(profile.employeeNo)}"></label></div>
   <div class="profile-save"><span role="status"></span><button class="btn primary" type="submit" disabled>保存修改</button></div>
  </form></div>`;
}

function mountProfile(main) {
 const form=main.querySelector('#profile-form'), profile=currentProfile();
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
 form.addEventListener('input',()=>{status.textContent='';sync()});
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
  if(phone&&!/^1[3-9]\d{9}$/.test(phone)){
   status.textContent='请填写 11 位国内手机号。';form.elements.phone.focus();return;
  }
  if(employeeNo&&!/^[A-Za-z0-9_-]{1,32}$/.test(employeeNo)){
   status.textContent='工号可使用字母、数字、下划线和连字符。';form.elements.employeeNo.focus();return;
  }
  saving=true;sync();form.inert=true;
  try{
   if(connected){connected.user.profile=await post('profile',{phone,employeeNo,avatar,revision:profile.revision})}
   else{
    S.personalProfile={phone,employeeNo,revision:profile.revision+1,
     preview:avatar===undefined?profile.preview:avatar?'data:image/jpeg;base64,'+avatar:''};
    save();
   }
   if(current()[0]==='profile')render();
   toast('个人资料已保存');
  }catch(error){status.textContent=error.message}
  finally{saving=false;form.inert=false;sync()}
 };
}
