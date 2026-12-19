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
  const globals = unit('ui.js', 'function uiSearch(', null, {esc:String,ic:()=>'<svg></svg>'});
  const ctx = unit('task-assignment.js', 'function assignmentChoices(', 'function assignmentCourseOptions(', globals);
  const options=[{id:'intro',label:'入职课程'}];
  assert.match(ctx.assignmentChoices('courses','课程',options,true), /class="filter-query batch-search"/);
  assert.doesNotMatch(ctx.assignmentChoices('courses','课程',options,true), /class="list-search/);
  assert.doesNotMatch(ctx.assignmentChoices('courses','课程',[],true), /type="search"/);
});

test('dist/ui.js primitives emit consistent Tahoe markup', () => {
  const ui = unit('ui.js', 'function uiSearch(', null, {esc:String,ic:name=>`<svg data-ic="${name}"></svg>`});
  const search = ui.uiSearch({cls:'task-search',name:'query',value:'入职',placeholder:'搜索任务',submitText:'搜索'});
  assert.match(search, /class="filter-query task-search"/);
  assert.match(search, /data-ic="search"/);
  assert.match(search, /type="search" name="query" value="入职"/);
  assert.match(search, /<button type="submit" class="linkbtn">搜索<\/button>/);

  const disc = ui.uiDisclosure('展开更多', '<p>内容</p>', {cls:'overview-more'});
  assert.match(disc, /<details class="ui-disclosure overview-more">/);
  assert.match(disc, /data-ic="down"/);

  const footer = ui.uiDialogFooter('<button class="btn primary">确认</button>', {summaryCls:'batch-selection'});
  assert.match(footer, /class="actions ui-dialog-footer"/);
  assert.match(footer, /class="footnote ui-dialog-summary batch-selection"/);

  const banner = ui.uiBanner('<p>提示</p>', {tone:'warn',cls:'note',hidden:true});
  assert.match(banner, /class="ui-banner is-warn note" role="status" hidden/);
});

test('bindUiChoiceSearch defers filtering during IME composition and filters on compositionend', () => {
  const ui = unit('ui.js', 'function uiSearch(', null, {esc:String,ic:()=>''});
  const listeners = new Map();
  const rows = [
    {dataset: {choice: '市场部 课程'}, hidden: false},
    {dataset: {choice: '研发部 课程'}, hidden: false},
  ];
  const emptyNode = {hidden: true};
  const block = {
    querySelectorAll: () => rows,
    querySelector: () => emptyNode,
  };
  const search = {
    value: '',
    closest: () => block,
    addEventListener: (type, fn) => listeners.set(type, fn),
  };
  ui.bindUiChoiceSearch({querySelectorAll: () => [search]});

  search.value = 'shichang';
  listeners.get('input')({isComposing: true});
  assert.equal(rows[0].hidden, false);
  assert.equal(rows[1].hidden, false);
  assert.equal(emptyNode.hidden, true);

  search.value = '市场';
  listeners.get('compositionend')({});
  assert.equal(rows[0].hidden, false);
  assert.equal(rows[1].hidden, true);
  assert.equal(emptyNode.hidden, true);

  search.value = '不存在';
  listeners.get('input')({isComposing: false});
  assert.equal(rows[0].hidden, true);
  assert.equal(rows[1].hidden, true);
  assert.equal(emptyNode.hidden, false);
});

test('bindSelectMenu closes when clicking an open trigger or clicking outside', () => {
  const docListeners = new Map();
  const makeNode = () => ({
    className: '',
    dataset: {},
    style: {},
    attributes: new Map(),
    listeners: new Map(),
    children: [],
    classList: { contains: () => false },
    firstElementChild: { textContent: '' },
    closest: () => null,
    setAttribute(k, v) { this.attributes.set(k, String(v)); },
    removeAttribute(k) { this.attributes.delete(k); },
    addEventListener(type, fn) { this.listeners.set(type, fn); },
    contains(target) { return target === this || this.children.includes(target); },
    append(...nodes) { this.children.push(...nodes); },
    querySelector() { return null; },
    dispatchEvent() {},
  });
  const ctx = unit('dropdowns.js', 'function bindSelectMenu(', 'function mountHeadFilter(', {
    ic: () => '',
    placeDropdownPopup: () => {},
    document: {
      createElement: () => makeNode(),
      addEventListener: (type, fn) => docListeners.set(type, fn),
    },
  });
  const select = Object.assign(makeNode(), {
    options: [{label: '全公司', disabled: false}, {label: '市场部', disabled: false}],
    selectedIndex: 0,
    selectedOptions: [{label: '全公司'}],
    disabled: false,
  });
  const trigger = Object.assign(makeNode(), {
    isConnected: true,
    focus() {},
    getBoundingClientRect: () => ({width: 120, bottom: 40, top: 10, left: 0, right: 120}),
  });
  let open = false;
  const popup = Object.assign(makeNode(), {
    id: 'sel-1',
    matches: sel => sel === ':popover-open' && open,
    showPopover() { open = true; },
    hidePopover() { open = false; },
    closest: () => null,
  });
  ctx.bindSelectMenu(select, trigger, popup);

  // Open via trigger click
  trigger.listeners.get('pointerdown')({});
  trigger.listeners.get('click')({target: trigger, preventDefault(){}, stopPropagation(){}});
  assert.equal(open, true);

  // Simulate browser popover="auto" light-dismiss closing before click on open trigger
  trigger.listeners.get('pointerdown')({});
  open = false;
  trigger.listeners.get('click')({target: trigger, preventDefault(){}, stopPropagation(){}});
  assert.equal(open, false);

  // Open again, then close by clicking outside
  trigger.listeners.get('pointerdown')({});
  trigger.listeners.get('click')({target: trigger, preventDefault(){}, stopPropagation(){}});
  assert.equal(open, true);
  docListeners.get('pointerdown')({target: makeNode()});
  assert.equal(open, false);
});

test('bindDateMenu updates date input, enforces min date, and closes on outside click', () => {
  const docListeners = new Map();
  const makeNode = () => ({
    className: '',
    dataset: {},
    style: {},
    innerHTML: '',
    textContent: '',
    attributes: new Map(),
    listeners: new Map(),
    classList: { contains: () => false, toggle() {} },
    closest: () => null,
    setAttribute(k, v) { this.attributes.set(k, String(v)); },
    removeAttribute(k) { this.attributes.delete(k); },
    addEventListener(type, fn) { this.listeners.set(type, fn); },
    contains(target) { return target === this; },
    querySelector() { return valueNode; },
  });
  const valueNode = makeNode();
  const ctx = unit('dropdowns.js', 'function bindDateMenu(', 'function mountDatePickers(', {
    ic: () => '',
    day: () => '2026-12-13',
    placeDropdownPopup: () => {},
    Event: class { constructor(type) { this.type = type; } },
    document: { addEventListener: (type, fn) => docListeners.set(type, fn) },
  });
  const dispatched = [];
  const input = Object.assign(makeNode(), {
    value: '2026-12-13',
    min: '2026-12-13',
    max: '',
    required: true,
    disabled: false,
    dispatchEvent(ev) { dispatched.push(ev.type); },
  });
  const trigger = Object.assign(makeNode(), { isConnected: true, focus() {} });
  let open = false;
  const popup = Object.assign(makeNode(), {
    matches: sel => sel === ':popover-open' && open,
    showPopover() { open = true; },
    hidePopover() { open = false; },
  });
  ctx.bindDateMenu(input, trigger, popup);
  assert.equal(valueNode.textContent, '2026-12-13');

  // Open picker
  trigger.listeners.get('pointerdown')({});
  trigger.listeners.get('click')({preventDefault(){}, stopPropagation(){}});
  assert.equal(open, true);
  assert.match(popup.innerHTML, /2026 年 12 月/);
  assert.match(popup.innerHTML, /data-date="2026-12-12"[^>]*disabled/);

  // Pick a valid date
  const pickBtn = { disabled: false, dataset: { dateAct: 'pick', date: '2026-12-20' } };
  popup.listeners.get('click')({
    stopPropagation() {},
    target: { closest: () => pickBtn },
  });
  assert.equal(input.value, '2026-12-20');
  assert.equal(valueNode.textContent, '2026-12-20');
  assert.deepEqual(dispatched, ['input', 'change']);
  assert.equal(open, false);

  // Open and close by clicking outside
  trigger.listeners.get('pointerdown')({});
  trigger.listeners.get('click')({preventDefault(){}, stopPropagation(){}});
  assert.equal(open, true);
  docListeners.get('pointerdown')({target: makeNode()});
  assert.equal(open, false);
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

test('report filters collapse course and task into advanced panel and hide reset when empty', () => {
  const course = {id:'c1', title:'云原生实践'};
  const task = {id:'t1', course:'c1', title:'新人必修', due:'2026-12-20', people:['u1']};
  const base = {
    S:{tasks:[task]},
    depts:['研发中心'],
    reportable:()=>[course],
    dataScope:()=>'all',
    leadDepts:()=>[],
    assignmentTitle:t=>t.title,
    opt:(v,sel,label=v)=>`<option value="${v}"${v===sel?' selected':''}>${label}</option>`,
    dateRangeControl:()=>'<div class="report-range"></div>',
    reportDateLabel:()=>'',
    ic:()=>'',
    action:(label,act)=>`<button data-act="${act}">${label}</button>`,
    btn:(label,act)=>`<button data-act="${act}">${label}</button>`,
    filterTags:(items)=>items.filter(([,l])=>l).map(([k,l])=>`<tag data-k="${k}">${l}</tag>`).join(''),
  };
  const idle = unit('admin.js', 'function reportFilters(', 'function reportView(', {
    ...base, transient:{reportDept:'',reportCourse:'',reportTask:'',reportFrom:'',reportTo:'',reportAdvanced:false},
  });
  const idleHtml = idle.reportFilters([['u1','张三','研发中心']]);
  assert.match(idleHtml, /id="report-advanced" hidden/);
  assert.doesNotMatch(idleHtml, /data-act="reset-report-filters"/);
  assert.match(idleHtml, /新人必修 · 2026-12-20/);

  const active = unit('admin.js', 'function reportFilters(', 'function reportView(', {
    ...base, transient:{reportDept:'',reportCourse:'c1',reportTask:'',reportFrom:'',reportTo:'',reportAdvanced:true},
  });
  const activeHtml = active.reportFilters([['u1','张三','研发中心']]);
  assert.match(activeHtml, /data-act="reset-report-filters"/);
  assert.match(activeHtml, /<tag data-k="reportCourse">云原生实践<\/tag>/);
});

test('recordTable omits mobile labels on title and optional action column', () => {
  const ctx = unit('admin.js', 'function table(', 'function newDraft(', {esc:String});
  const html = ctx.recordTable(['标题','状态','操作'],[['公告 A','已发布','<button>更多</button>']],true);
  assert.match(html, /class="mobile-table mobile-records has-actions"/);
  assert.doesNotMatch(html, /mobile-cell-label"[^>]*>标题</);
  assert.match(html, /mobile-cell-label"[^>]*>状态</);
  assert.doesNotMatch(html, /mobile-cell-label"[^>]*>操作</);
});

test('UI theme guardrails: search inputs, disclosures, icons, ui.js load order, and CSS tokens stay consistent', () => {
  const distDir = path.join(__dirname, '../dist');
  const css = fs.readFileSync(path.join(distDir, 'style.css'), 'utf8');
  const html = fs.readFileSync(path.join(distDir, 'index.html'), 'utf8');
  const appJs = fs.readFileSync(path.join(distDir, 'app.js'), 'utf8');
  const jsFiles = fs.readdirSync(distDir).filter(f => f.endsWith('.js'));

  // 0. index.html must load ui.js immediately after app.js.
  assert.match(html, /<script src="app\.js"><\/script><script src="ui\.js"><\/script>/);

  // 1. Every <input type="search"> must sit inside a .filter-query container (or inside ui.js uiSearch).
  for (const file of jsFiles) {
    const src = fs.readFileSync(path.join(distDir, file), 'utf8');
    const matches = [...src.matchAll(/<input\b[^>]*type=["']?search["']?[^>]*>/g)];
    for (const m of matches) {
      const before = src.slice(Math.max(0, m.index - 180), m.index);
      assert.match(before, /filter-query/, `${file} has a raw search input without .filter-query`);
    }
  }

  // 2. Every <details class="..."> in dist/*.js must hide the native ::-webkit-details-marker in style.css.
  const detailsClasses = new Set();
  for (const file of jsFiles) {
    const src = fs.readFileSync(path.join(distDir, file), 'utf8');
    for (const m of src.matchAll(/<details\b[^>]*class="([^"]+)"/g)) {
      const cls = m[1].trim().split(/[\s$]/)[0];
      if (cls) detailsClasses.add(cls);
    }
  }
  assert.ok(detailsClasses.size > 0);
  for (const cls of detailsClasses) {
    const hasMarkerReset =
      new RegExp(`\\.${cls}\\b[^\\n]*::-webkit-details-marker`).test(css) ||
      (cls === 'catalog-filter-menu' && /\.catalog-filter-trigger::-webkit-details-marker/.test(css));
    assert.ok(hasMarkerReset, `details.${cls} is missing ::-webkit-details-marker reset in dist/style.css`);
  }

  // 3. Every static ic('name') call across dist/*.js must reference a defined icon path in app.js.
  const pathsBlock = appJs.slice(appJs.indexOf('const paths={'), appJs.indexOf('};', appJs.indexOf('const paths={')) + 2);
  const definedIcons = new Set([...pathsBlock.matchAll(/([A-Za-z0-9_]+):'/g)].map(m => m[1]));
  for (const file of jsFiles) {
    const src = fs.readFileSync(path.join(distDir, file), 'utf8');
    for (const m of src.matchAll(/\bic\('([A-Za-z0-9_]+)'\)/g)) {
      assert.ok(definedIcons.has(m[1]), `${file} references unknown icon ic('${m[1]}')`);
    }
  }

  // 4. New styles appended after the theme consistency anchor must not introduce legacy warm-theme hex colors.
  const anchor = '/* Theme consistency baseline: keep new components aligned with Tahoe tokens. */';
  const anchorIndex = css.indexOf(anchor);
  assert.ok(anchorIndex > 0, 'Missing theme consistency baseline anchor in dist/style.css');
  const tail = css.slice(anchorIndex);
  const forbiddenWarmHex = ['#231a15', '#685a4f', '#9b3600', '#efd5c3', '#efe0d3', '#fff4ec', '#a82e25'];
  for (const hex of forbiddenWarmHex) {
    assert.ok(!tail.toLowerCase().includes(hex), `Forbidden legacy warm color ${hex} found in new CSS`);
  }
  assert.match(css, /\.filter-query input\[type="search"\]/);
  assert.match(tail, /--ui-surface:/);
});

test('Vue users handoff opens onboarding only for an authorized active employee', () => {
  const selected = [];
  const location = {hash: '#/users?onboarding=staff'};
  const ctx = unit('onboarding.js', 'function openOnboardingFromRoute(', null, {
    connected: {user: {id:'admin'}}, current: () => ['users'],
    canManageUsers: () => true, canAssign: () => true,
    URLSearchParams, location,
    history: {replaceState: (_, __, hash) => {location.hash = hash;}},
    href: route => `#/${route}`,
    S: {accounts:[{id:'staff',status:'active'},{id:'admin',status:'active'},{id:'disabled',status:'disabled'}]},
    listPages: new Map(), openOnboardingPacks: user => selected.push(user.id),
  });
  ctx.openOnboardingFromRoute();
  assert.deepEqual(selected, ['staff']);
  assert.equal(location.hash, '#/users');
  ctx.openOnboardingFromRoute();
  location.hash = '#/users?onboarding=disabled';
  ctx.openOnboardingFromRoute();
  location.hash = '#/users?onboarding=admin';
  ctx.openOnboardingFromRoute();
  ctx.canAssign = () => false;
  location.hash = '#/users?onboarding=staff';
  ctx.openOnboardingFromRoute();
  assert.deepEqual(selected, ['staff']);
});

test('Vue course detail hands quiz off to the authenticated legacy course route once', () => {
  const calls = [];
  const location = {hash:'#/courses/course-a?quiz=1'};
  const ctx = unit('events.js','function renderWithMigrationHandoff('," window.addEventListener('hashchange'",{
    current:()=>['courses','course-a'],location,URLSearchParams,connected:true,
    render:()=>{},openOnboardingFromRoute:()=>{},visible:()=>true,course:()=>({id:'course-a'}),
    href:(route,id)=>`#/${route}/${id}`,history:{replaceState:(_,__,hash)=>{location.hash=hash;}},
    quizDialog:async(id,edit)=>calls.push([id,edit]),toast:()=>{},
  });
  ctx.renderWithMigrationHandoff();
  assert.deepEqual(calls,[['course-a',false]]);
  assert.equal(location.hash,'#/courses/course-a');
  ctx.renderWithMigrationHandoff();assert.equal(calls.length,1);
});
