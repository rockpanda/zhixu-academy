 const reportDatePresets=['今天','近 7 天','近 30 天','本月','上月'];
 const dateUTC=value=>new Date(value+'T00:00:00Z');
 const dateISO=date=>date.toISOString().slice(0,10);
 const dateAfter=(value,days)=>{
  const date=dateUTC(value);
  date.setUTCDate(date.getUTCDate()+days);
  return dateISO(date);
 };
 const shiftMonth=(value,months)=>{
  const date=dateUTC(value+'-01');
  date.setUTCMonth(date.getUTCMonth()+months);
  return dateISO(date).slice(0,7);
 };
 let reportCalendar;

 function reportDateLabel() {
  const {reportFrom,reportTo}=transient;
  return reportFrom&&reportTo?`${reportFrom} 至 ${reportTo}`:'';
 }

 function dateRangeControl(id,from,to,placeholder='选择日期范围') {
  const label=from&&to?`${from} 至 ${to}`:'';
  return `<div class="report-range" id="${id}" data-from="${esc(from||'')}" data-to="${esc(to||'')}">
   <button type="button" class="report-range-button" data-range-action="open" data-active="${Boolean(label)}"
    aria-haspopup="dialog" aria-expanded="false" aria-controls="${id}-calendar" aria-label="${esc(label?placeholder+' '+label:placeholder)}">
    ${ic('cal')}<span>${esc(label||placeholder)}</span>
   </button>
   <div class="report-calendar" id="${id}-calendar" role="dialog" aria-label="${esc(placeholder)}" hidden></div>
  </div>`;
 }

 function resetReportPages() {
  listPages.delete('report');
  listPages.delete('report-depts');
 }

 function changeReportFilter(key,value) {
  resetReportPages();
  transient[key]=value;
  if(key==='reportDept'||key==='reportCourse')transient.reportTask='';
  render();
  focusSelect(document.querySelector(`[data-rfilter="${key}"]`));
 }

 function applyReportDateRange(from,to) {
  resetReportPages();
  Object.assign(transient,{reportFrom:from,reportTo:to});
  render();
  document.querySelector('#report-range .report-range-button')?.focus({preventScroll:true});
 }

 function pickReportPreset(index) {
  const today=day(), month=today.slice(0,7), first=month+'-01';
  if(index===0)return [today,today];
  if(index===1)return [day(-6),today];
  if(index===2)return [day(-29),today];
  if(index===3)return [first,dateAfter(shiftMonth(month,1)+'-01',-1)];
  return [shiftMonth(month,-1)+'-01',dateAfter(first,-1)];
 }

 function drawReportCalendar(popup,focus) {
  const {month,from,to,focused,preset}=reportCalendar;
  const first=month+'-01';
  const start=dateAfter(first,-((dateUTC(first).getUTCDay()+6)%7));
  const heading=`${Number(month.slice(0,4))} 年 ${Number(month.slice(5))} 月`;
  const today=day();
  const dates=Array.from({length:42},(_,index)=>{
   const date=dateAfter(start,index), edge=date===from||date===to;
   const middle=from&&to&&date>from&&date<to;
   return `<div class="calendar-cell${middle?' calendar-between':''}${edge?' calendar-edge':''}${date===from?' calendar-start':''}${date===to?' calendar-end':''}">
    <button type="button" data-range-action="day" data-date="${date}" aria-label="${date}" aria-pressed="${Boolean(edge||middle)}"
     tabindex="${date===focused?0:-1}" ${date===today?'aria-current="date"':''} class="${date.startsWith(month)?'':'calendar-other-month'}">${Number(date.slice(-2))}</button>
   </div>`;
  }).join('');
  const count=from&&to?`共 ${Math.round((dateUTC(to)-dateUTC(from))/86400000)+1} 天`:from?'请选择结束日期':'请选择起始日期';
  popup.innerHTML=`<div class="calendar-presets" aria-label="快捷日期">${reportDatePresets.map((label,index)=>
   `<button type="button" data-range-action="preset" data-index="${index}" aria-pressed="${index===preset}">${label}</button>`).join('')}</div>
   <div class="calendar-content">
    <div class="calendar-heading">
     <button type="button" class="iconbtn" data-range-action="prev" aria-label="上个月">${ic('left')}</button>
     <b aria-live="polite">${heading}</b>
     <button type="button" class="iconbtn" data-range-action="next" aria-label="下个月">${ic('chevr')}</button>
    </div>
    <div class="calendar-grid">
     ${Array.from('一二三四五六日',day=>`<span class="calendar-weekday" aria-hidden="true">${day}</span>`).join('')}
     ${dates}
    </div>
    <div class="calendar-footer">
     <span class="calendar-count" aria-live="polite">${count}</span>
     <button type="button" class="linkbtn" data-range-action="clear">清除</button>
     <button type="button" class="btn calendar-confirm" data-range-action="apply" ${to?'':'disabled'}>确定</button>
    </div>
   </div>`;
  if(focus)popup.querySelector(focus)?.focus({preventScroll:true});
 }

 function closeReportCalendar(control,restoreFocus=false) {
  control.querySelector('.report-calendar').hidden=true;
  const button=control.querySelector('.report-range-button');
  button.setAttribute('aria-expanded','false');
  if(restoreFocus)button.focus({preventScroll:true});
 }

 function alignReportCalendar(popup) {
  popup.style.right='0';
  const rect=popup.getBoundingClientRect();
  const width=document.documentElement.clientWidth;
  const offset=Math.min(0,rect.left-12)+Math.max(0,rect.right-width+12);
  popup.style.right=offset+'px';
 }

 document.addEventListener('click',event=>{
  const control=event.target.closest('.report-range')||document.querySelector('.report-range:has(.report-calendar:not([hidden]))');
  if(!control)return;
  const popup=control.querySelector('.report-calendar');
  const button=event.target.closest('[data-range-action]');
  if(!control.contains(event.target)){if(!popup.hidden)closeReportCalendar(control);return;}
  if(!button||button.disabled)return;
  const actionName=button.dataset.rangeAction;
  if(actionName==='open'){
   if(!popup.hidden){closeReportCalendar(control);return;}
   const {from,to}=control.dataset;
   const focused=from||day();
   reportCalendar={from,to,month:focused.slice(0,7),focused,preset:-1};
   drawReportCalendar(popup);
   popup.hidden=false;
   button.setAttribute('aria-expanded','true');
   alignReportCalendar(popup);
   popup.querySelector(`[data-date="${focused}"]`)?.focus({preventScroll:true});
   return;
  }
  if(actionName==='clear'||actionName==='apply'){
   const detail=actionName==='clear'?{from:'',to:''}:{from:reportCalendar.from,to:reportCalendar.to};
   control.dispatchEvent(new CustomEvent('date-range-change',{bubbles:true,detail}));
   return;
  }
  if(actionName==='prev'||actionName==='next'){
   reportCalendar.month=shiftMonth(reportCalendar.month,actionName==='prev'?-1:1);
   reportCalendar.focused=reportCalendar.month+'-01';
   drawReportCalendar(popup,`[data-range-action="${actionName}"]`);
   return;
  }
  if(actionName==='preset'){
   const preset=Number(button.dataset.index);
   const [from,to]=pickReportPreset(preset);
   reportCalendar={from,to,focused:from,month:from.slice(0,7),preset};
   drawReportCalendar(popup,`[data-index="${preset}"]`);
   return;
  }
  const {date}=button.dataset;
  const {from,to}=reportCalendar;
  if(from&&!to){
   [reportCalendar.from,reportCalendar.to]=date<from?[date,from]:[from,date];
  }else{
   Object.assign(reportCalendar,{from:date,to:''});
  }
  Object.assign(reportCalendar,{focused:date,month:date.slice(0,7),preset:-1});
  drawReportCalendar(popup,`[data-date="${date}"]`);
 });

 document.addEventListener('date-range-change',event=>{
  if(event.target.id==='report-range')applyReportDateRange(event.detail.from,event.detail.to);
 });

 document.addEventListener('keydown',event=>{
  const popup=document.querySelector('.report-calendar:not([hidden])');
  if(!popup)return;
  if(event.key==='Escape'&&popup.closest('.report-range').contains(event.target)){
   event.preventDefault();
   closeReportCalendar(popup.parentElement,true);
   return;
  }
  const offset={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[event.key];
  if(!offset||!popup.contains(event.target)||!event.target.dataset.date)return;
  event.preventDefault();
  const date=dateAfter(event.target.dataset.date,offset);
  Object.assign(reportCalendar,{focused:date,month:date.slice(0,7)});
  drawReportCalendar(popup,`[data-date="${date}"]`);
 });

 window.addEventListener('resize',()=>{
  const popup=document.querySelector('.report-calendar:not([hidden])');
  if(popup)alignReportCalendar(popup);
 });
