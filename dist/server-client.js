
 async function requestJson(url,options={}){const r=await fetch(url,{credentials:'same-origin',cache:'no-store',...options});let value;try{value=await r.json()}catch{throw Error('未收到服务响应，请检查网络后重试。')}
  if(r.status===401){location.assign('/login');throw Error('登录已过期。')}if(!r.ok)throw Object.assign(Error(value.error||'保存失败，请重试。'),{status:r.status});return value}
 const post=(op,body)=>requestJson('/api/'+op,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),keepalive:op==='progress'&&JSON.stringify(body).length<16000});
 function postUpload(body, headers, onProgress, onSent) {
  return new Promise((resolve, reject) => {
   const request = new XMLHttpRequest();
   request.open('POST', '/api/upload');
   request.responseType = 'json';
   Object.entries(headers).forEach(([key, value]) => request.setRequestHeader(key, value));
   if (onProgress) request.upload.onprogress = event => {
    if (event.lengthComputable) onProgress(event.loaded);
   };
   if (onSent) request.upload.onload = onSent;
   request.onload = () => {
    if (request.status === 401) location.assign('/login');
    const result = request.response || {};
    if (request.status === 201 || request.status === 202 || request.status === 409) resolve({status: request.status, result});
    else reject(Error(result.error || '未能完成上传，请重试。'));
   };
   request.onerror = request.onabort = () => reject(Error('上传连接中断，请重试。'));
   request.send(body);
  });
 }
 async function sendUpload(body, headers, onProgress, onSent) {
  let error;
  for (let attempt = 0; attempt < 3; attempt++) {
   try { return await postUpload(body, headers, onProgress, onSent); }
   catch (reason) { error = reason; }
  }
  throw error;
 }
 function uploadToService(file, {duration, updateStatus} = {}) {
  const chunkSize = 256 * 1024 * 1024;
  const base = {'X-File-Name': encodeURIComponent(file.name)};
  if (duration) base['X-Video-Duration'] = String(duration);
  const report = loaded => { if (updateStatus) updateStatus(`正在上传课件 ${Math.floor(100 * loaded / file.size)}%`); };
  if (file.size <= chunkSize) {
   if (updateStatus) updateStatus('正在上传课件…');
   return sendUpload(file, base, loaded => report(loaded), () => { if (updateStatus) updateStatus('上传完成，正在检测文件…'); })
    .then(({status, result}) => {
     if (status === 201 && result.id) return result;
     throw Error(result.error || '未能完成上传，请重试。');
    });
  }
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  const uploadId = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
  if (updateStatus) updateStatus('正在上传课件…');
  const step = async offset => {
   if (offset >= file.size) throw Error('未能完成上传，请重试。');
   const end = Math.min(offset + chunkSize, file.size);
   const headers = {...base, 'X-Upload-Id': uploadId, 'X-Upload-Offset': String(offset), 'X-Upload-Total': String(file.size)};
   const {status, result} = await sendUpload(file.slice(offset, end), headers, loaded => report(offset + loaded),
    () => { if (end === file.size && updateStatus) updateStatus('上传完成，正在检测文件…'); });
   if (status === 201 && result.id) return result;
   const received = Number(result.received);
   if (Number.isFinite(received) && received > offset && received < file.size) return step(received);
   throw Error(result.error || (received >= file.size ? '文件已传到服务器，但没有完成保存，请重试。' : '上传连接中断，请重试。'));
  };
  return step(0);
 }
 let studyQueue=Promise.resolve(),pendingStudy=new Map(),lastStudyError=0;
 function studyError(error,retry){
  if(Date.now()-lastStudyError<12000)return;
  toast(error.message+(retry?' 连接恢复后会在本页重试。':''));
  lastStudyError=Date.now();
 }
 function beginStudy(c,ch){
  const clock={ready:false,waiting:false};
  const body={course:c.id,chapter:ch.id,version:c.version};
  clock.start=()=>{
   if(clock.waiting||clock.ready||clock.blocked)return;
   clock.waiting=true;
   studyQueue=studyQueue.then(async()=>{
    try{
     await post('study-start',body);
     clock.ready=true;
    }catch(error){
     clock.blocked=[400,401,403,404,409].includes(error.status);
     studyError(error,!clock.blocked);
    }finally{clock.waiting=false}
   });
  };
  clock.start();
  return clock;
 }
 function flushStudy(){
  // Do not send writes queued after a different chapter's start request.
  const batch=[...pendingStudy];
  studyQueue=studyQueue.then(async()=>{
   for(const [key,b] of batch){
    if(pendingStudy.get(key)!==b)continue;
    try{
     const {record}=await post('progress',b);
     if(pendingStudy.get(key)===b)pendingStudy.delete(key);
     if(mediaSession?.c.id===b.course&&mediaSession.ch.id===b.chapter&&mediaSession.c.version===b.version)
      mediaSession.confirmCompletion(record);
    }catch(error){
     const rejected=[400,401,403,404,409].includes(error.status);
     if(rejected&&pendingStudy.get(key)===b)pendingStudy.delete(key);
     studyError(error,!rejected);
    }
   }
  });
  return studyQueue;
 }
 function queueStudyWrite(){
  if(!connected||!mediaSession?.clock.ready)return;
  const {c,ch,m}=mediaSession;
  pendingStudy.set(c.id+':'+ch.id,{course:c.id,chapter:ch.id,version:c.version,record:structuredClone(m)});
  flushStudy();
 }
 function retryStudy(){
  mediaSession?.clock.start();
  if(pendingStudy.size)flushStudy();
 }
 function applySnapshot(snapshot){
  S=snapshot.state;
  people.splice(0,people.length,...snapshot.people);
  depts.splice(0,depts.length,...snapshot.depts);
  if(snapshot.subjects)subjects.splice(0,subjects.length,...snapshot.subjects);
  if(snapshot.tags)tags.splice(0,tags.length,...snapshot.tags);
  Object.assign(connected.user,snapshot.user);
  myDept=connected.user.dept;
  displayName=connected.user.name;
  initial=esc(displayName.slice(-1));
 }
 async function updateServerView(){await studyQueue;const snap=await requestJson('/api/state');applySnapshot(snap);render()}
 if(connected){
  let refreshSeq=0,locked=false;
  window.addEventListener('hashchange',()=>{const seq=++refreshSeq;const route=current()[0];if(['editor','learn'].includes(route))return;setTimeout(async()=>{try{await studyQueue;const s=await requestJson('/api/state');if(seq!==refreshSeq||dlg.open||document.querySelector('#profile-form[data-dirty], #role-form[data-dirty], #login-copy-form[data-dirty]')||['learn','editor'].includes(current()[0]))return;applySnapshot(s);render()}catch(e){toast(e.message)}},0)});
  window.addEventListener('online',retryStudy);
  setInterval(retryStudy,15000);
  document.addEventListener('submit',async e=>{const form=e.target;if(form.id!=='assign-form')return;e.preventDefault();e.stopImmediatePropagation();if(locked)return;locked=true;
   try{const fd=new FormData(form);const args={id:form.dataset.requestId||(form.dataset.requestId=uid()),course:fd.get('course'),people:fd.getAll('people'),due:fd.get('due'),late:fd.has('late')};await post('task',args);await updateServerView();toast('学习任务已指派，站内通知已送达')}catch(err){toast(err.message)}finally{locked=false}},true);
  document.addEventListener('click',async e=>{const b=e.target.closest('[data-act]');if(!b)return;const a=b.dataset.act;
   if(!['logout','publish','save-draft','confirm-unpublish','republish','publish-reviewed','apply-course-operation','remind','toggle-featured','read','read-all'].includes(a))return;
   e.preventDefault();e.stopImmediatePropagation();if(locked)return;locked=true;
   try{
    if(a==='logout'){if(mediaSession)queueStudyWrite();await flushStudy();if(pendingStudy.size){toast('进度尚未同步，请稍后重试退出');return}const f=document.createElement('form');f.method='post';f.action='/logout';document.body.append(f);f.submit();return}
    if(a==='publish'||a==='save-draft'){
     if(!canEdit()||!editDraft||uploading)return;
     const publish=a==='publish';
     if(!captureDraft(publish))return;
     const draft=editDraft;
     const saved=await post('course',{course:draft,publish,saveIfConverting:publish});
     const status=saved.status||(publish?(canPublish()?'已发布':'待审核'):'草稿');
     if(status==='草稿'&&saved.conversion){
      conversionDraftId=draft.id;
     }else if(conversionDraftId===draft.id)conversionDraftId=null;
     editDraft=null;editorKey='';
     try{applySnapshot(await requestJson('/api/state'))}
     catch(error){go('editor');toast('课程已保存，请刷新课程列表。');return}
     go('editor');
     const messages={草稿:'课程草稿已保存',已发布:'课程已发布',待审核:'已提交审核'};
     toast(saved.conversion?'草稿已保存，可稍后返回发布。':messages[status]);
     return;
    }

    if(a==='apply-course-operation'){
     if(b.disabled||!courseToolsAvailable())return;
     const {operation,id}=b.dataset;
     const permanent=operation==='purge';
     if(permanent&&!canPurgeCourses())return;
     const item=permanent||operation==='restore'?recycledCourses().find(c=>c.id===id):course(id);
     if(!canChangeCourseVisibility(item))return;
     const revision=permanent||operation==='delete'?Number(b.dataset.revision):item.revision;
     await post('course-organize',{operation,items:[{id,revision}],confirm:permanent});
     await updateServerView();
     toast({pin:'课程已置顶',unpin:'已取消置顶',delete:'已移入回收站',restore:'课程已恢复',purge:'课程已永久删除'}[operation]);
     return;
    }
    if(a==='publish-reviewed'){
     const item=course(b.dataset.id);
     if(!canChangeCourseVisibility(item)||(S.edits[item.id]||item).status!=='待审核')return;
     await post('course-review-publish',{id:item.id,revision:item.revision});
     await updateServerView();
     toast('课程已发布');
     return;
    }
    if(a==='confirm-unpublish'||a==='republish'){
     const item=course(b.dataset.id), republishing=a==='republish';
     if(!canChangeCourseVisibility(item))return;
     await post(republishing?'republish':'unpublish',{id:item.id,revision:item.revision});
     await updateServerView();
     toast(republishing?'课程已上架':'课程已下架');
     return;
    }
    if(a==='remind'){const r=await post('remind',{id:b.dataset.id});await updateServerView();track(S.tasks.find(t=>t.id===b.dataset.id));toast(`已向 ${r.count} 名未完成人员发送催办`);return}
    if(a==='toggle-featured'){
     const item=course(b.dataset.id);
     if(!item||!canChangeCourseVisibility(item))return;
     const selected=!item.featured;
     await post('feature-course',{id:item.id,revision:item.revision,featured:selected});
     await updateServerView();
     toast(selected?'已加入首页精选':'已取消首页精选');
     return;
    }
    if(a==='read'||a==='read-all'){await post('read',{id:a==='read'?b.dataset.id:null});await updateServerView()}
   }catch(err){toast(err.message)}finally{locked=false}
  },true)
 }

