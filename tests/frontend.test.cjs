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
  const end = source.indexOf(next, start);
  assert.ok(start >= 0 && end > start);
  vm.runInNewContext(source.slice(start, end), globals, {filename: file});
  return globals;
}

test('course report uses scoped people, Shanghai dates and only real starts', () => {
  const c = {id: 'c', title: '课程', chapters: [{id:'ch'}]};
  const people = ['first','second','outside'].map(id => [id,id,'部门']);
  const ctx = unit('admin.js', 'function reportData()', 'function reportFilters(', {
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
