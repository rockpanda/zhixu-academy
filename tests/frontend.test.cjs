const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Production ships plain scripts sharing one global scope. Isolate each unit
// from the DOM, while executing the same code the browser loads.
function unit(file, first, next, globals) {
  const source = fs.readFileSync(path.join(__dirname, '../dist', file), 'utf8');
  const start = source.indexOf(first);
  const end = next ? source.indexOf(next, start) : source.length;
  assert.ok(start >= 0 && end > start);
  vm.runInNewContext(source.slice(start, end), globals, {filename: file});
  return globals;
}

test('course report uses scoped people, Shanghai dates and only real starts', () => {
  const c = {id: 'c', title: '课程', chapters: [{id:'ch'}]};
  const people = ['first','second','outside'].map(id => [id,id,'部门']);
  const ctx = unit('admin.js', 'function reportData(', 'function reportFilters(', {
    S: {reportPeople:['first','second'], tasks:[{id:'t',course:c.id,people:people.map(p=>p[0]),due:'2026-11-02'}]},
    people, reportable:()=>[c], course:()=>c, taskDone:()=>false,
    transient: {report:'课程明细',reportFrom:'2026-11-02',reportTo:'2026-11-02'},
    mark:(_,__,id)=>({updated: Date.parse(id==='second'?'2026-11-01T15:59Z':'2026-11-01T16:00Z')/1000,seconds:60,done:true}),
    fraction:(_,__,m)=>m.done?1:0,
  });
  const data = ctx.reportData();
  assert.equal(data.items.length,2);
  assert.equal(data.chapters[0].started,1);
  assert.deepEqual([...ctx.reportRows(data).rows[0]],['课程',1,1,'100%',1]);
});


test('overview reads unfiltered required assignments while explicit optional reports keep their own metrics', () => {
  const course = {id:'course', chapters:[]};
  const tasks = [
    {id:'required',course:course.id,people:['student'],due:'2026-12-12'},
    {id:'optional',course:course.id,people:['student'],due:'2026-12-12',required:false}
  ];
  const ctx = unit('admin.js', 'function reportData(', 'function reportFilters(', {
    S:{tasks}, people:[['student','学员','培训部']], reportable:()=>[course], course:()=>course,
    scopedPerson:()=>true, transient:{reportTask:'optional'}, taskDone:task=>task.id==='optional',
  });
  assert.equal(ctx.reportData({}).metricPairs.map(pair=>pair.t.id).join(), 'required');
  assert.equal(ctx.reportData().metricPairs.map(pair=>pair.t.id).join(), 'optional');
  assert.deepEqual([...ctx.reportDuration([{sec:240}])],[4,'分钟']);
});

test('assignment and onboarding pickers render the shared search control', () => {
  const ctx = unit('task-assignment.js', 'function assignmentChoices(', 'function assignmentCourseOptions(', {
    esc:String,ic:()=>'<svg></svg>'
  });
  const options=[{id:'intro',label:'入职课程'}];
  assert.match(ctx.assignmentChoices('courses','课程',options,true), /class="filter-query batch-search"/);
  assert.doesNotMatch(ctx.assignmentChoices('courses','课程',options,true), /class="list-search/);
  assert.doesNotMatch(ctx.assignmentChoices('courses','课程',[],true), /type="search"/);
});

function player(post) {
  return unit('server-client.js','let studyQueue=', 'function applySnapshot', {
    connected:true,mediaSession:null,structuredClone,toast:()=>{},post
  });
}

test('offline start and save retry in order, newer progress wins', async () => {
  let starts=0, writes=0, confirmed=0;
  const ctx=player(async (op,body)=>{
    if(op==='study-start'){
      if(++starts===1)throw new Error('offline');
      return {};
    }
    if(++writes===1)throw new Error('offline');
    return {record:body.record};
  });
  const c={id:'c',version:1},ch={id:'v'};
  const clock=ctx.beginStudy(c,ch);
  ctx.mediaSession={c,ch,clock,m:{seconds:2},confirmCompletion:r=>{confirmed=r.seconds}};
  await ctx.flushStudy();
  assert.equal(clock.ready,false);
  ctx.queueStudyWrite();
  ctx.retryStudy();
  await ctx.flushStudy();
  assert.equal(clock.ready,true);
  assert.equal(writes,0);
  ctx.queueStudyWrite();
  await vm.runInNewContext('studyQueue',ctx);
  assert.equal(confirmed,0);
  ctx.mediaSession.m.seconds=5;
  ctx.queueStudyWrite();
  ctx.retryStudy();
  await ctx.flushStudy();
  assert.equal(writes,2);
  assert.equal(confirmed,5);
});

test('a rejected progress update cannot mark completion or retry forever', async () => {
  let attempts=0, confirmations=0;
  const ctx=player(async ()=>{
    attempts++;
    throw Object.assign(new Error('chapter changed'),{status:409});
  });
  ctx.mediaSession={c:{id:'c',version:1},ch:{id:'v'},clock:{ready:true},
    m:{seconds:1},confirmCompletion:()=>confirmations++};
  ctx.queueStudyWrite();
  await ctx.flushStudy();
  await ctx.flushStudy();
  assert.equal(attempts,1);
  assert.equal(confirmations,0);
});

test('WeChat settings render a QR code and accept verification in the same card', async () => {
  const selectors = [
    '#wechat-actions','#wechat-setup','#wechat-state','#wechat-feedback',
    '#wechat-pin','#wechat-scan-hint','#wechat-cancel',
  ];
  const elements = Object.fromEntries(selectors.map(key=>[key,{hidden:true}]));
  const submit=[]; let hadFocus=false;
  const pin=elements['#wechat-pin'];
  pin.elements={pin:{value:'',focus:()=>{hadFocus=true}}};
  pin.reset=()=>{pin.elements.pin.value=''};
  elements['#wechat-actions'].replaceChildren=(...buttons)=>{submit.splice(0,submit.length,...buttons)};
  const img={removeAttribute:key=>{delete img[key]}};
  elements['#wechat-setup'].querySelector=()=>img;
  const root={
    isConnected:true,
    querySelector:key=>elements[key],
    querySelectorAll:()=>submit,
  };
  const calls=[];
  const ctx=unit('profile.js','function mountWechatNotices(',null,{
    document:{createElement:()=>({})},
    setTimeout:()=>1,
    clearTimeout:()=>{},
    requestJson:async()=>({state:'unbound'}),
    post:async (op,body)=>{
      calls.push([op,body]);
      if(op==='wechat/bind')return {id:'current-qr',image:'data:image/svg+xml;base64,fixture'};
      return {status:body.pin==='1234'?'confirmed':'pin'};
    },
  });
  const settle=()=>new Promise(resolve=>setImmediate(resolve));
  ctx.mountWechatNotices(root);
  await settle();
  assert.equal(submit[0].textContent,'扫码连接');
  submit[0].onclick();
  await settle();
  assert.equal(img.src,'data:image/svg+xml;base64,fixture');
  assert.equal(pin.hidden,false);
  assert.equal(hadFocus,true);
  pin.elements.pin.value='1234';
  pin.onsubmit({preventDefault(){}});
  await settle();
  assert.equal(calls.at(-1)[1].id,'current-qr');
  assert.equal(elements['#wechat-setup'].hidden,true);
  assert.equal(elements['#wechat-state'].textContent,'待激活');
  assert.match(elements['#wechat-feedback'].textContent,/给 ClawBot 发一条单聊消息/);
});

test('task filters combine dates, status and text while closure overrides due state', () => {
  const ctx=unit('tasks-admin.js','function assignmentPhase(', 'function phaseChip(',{days:()=>-2});
  const task={title:'入职基础',source:'培训中心',course:'cloud',due:'2026-12-10',people:['a','b']};
  assert.equal(ctx.assignmentPhase(task,1),'late');
  assert.equal(ctx.assignmentPhase(task,2),'done');
  assert.equal(ctx.assignmentPhase({...task,state:'ended'},1),'ended');
  assert.equal(ctx.assignmentPhase({...task,state:'withdrawn'},2),'withdrawn');
  const filter={query:'入职 架构',course:'cloud',phase:'late',from:'2026-12-01',to:'2026-12-10'};
  assert.equal(ctx.taskMatches(task,filter,'late','云原生架构'),true);
  assert.equal(ctx.taskMatches(task,{...filter,to:'2026-12-09'},'late','云原生架构'),false);
  assert.equal(ctx.taskMatches(task,filter,'ended','云原生架构'),false);
});
