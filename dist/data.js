const topics=[
 ['cloud','云原生架构与实践','技术研发','周明','研发中心','从容器、Pod 到集群调度，理解应用如何在 Kubernetes 上运行。','理解容器与 Pod','容器为应用提供独立的运行环境。Kubernetes 用 Pod 组织一个或多个紧密协作的容器。','一次应用发布','提交 Deployment 后，控制器维护所需副本数，调度器为待运行的 Pod 选择节点。','检查发布结果','观察可用副本数、Pod 就绪状态和服务访问结果，分别验证部署与访问。','集群中的角色','控制平面负责调度与协调，工作节点提供计算资源并运行工作负载。','拆解一次应用上线','把镜像版本、副本数、服务端口和发布验证步骤写入上线清单。'],
 ['ai','AI 工具与高效办公','通用能力','陈思','培训中心','从会议纪要和周报入手，把日常问题写成清楚、可复用的提示词。','把需求说清楚','先写明任务、读者和期望的结果。例如，为项目负责人整理本周三个待办事项。','给出边界与格式','把已知事实和参考材料交给工具，并指定产出的长度、栏目与表达方式。','人工复核输出','逐条核对负责人、时间和原始材料。遇到材料没有说明的内容，标记为待确认。','提示词的四个要素','用角色、任务、输入材料和输出格式组织一次提问。','把会议摘记变成待办','从一段会议记录中提取事项、责任人和时间，逐项对照原文。'],
 ['team','跨部门沟通与高效协作','通用能力','许晴','培训中心','通过一次项目交接，练习表达需求、对齐分工和确认交付标准。','明确共同目标','用一句话说明要解决的问题，再请协作方复述交付目标。','写清责任与时间','把工作拆成若干可以验收的事项，分别确认负责人、时间和依赖。','确认交接结果','把交接清单发给接收方，请对方确认已经收到的材料并标记缺口。','拆解协作场景','从发起方、协作方、接收方三个角度列出各自需要的信息。','起草一份交接记录','用目标、交付项、责任人与截止日期四列组织项目交接记录。'],
 ['data','企业数据管理基础','运营管理','沈远','运营中心','围绕一张业务报表，梳理指标定义、数据来源和核对方法。','先定义业务问题','确认谁使用这张报表、要做什么决定，以及统计覆盖的时间范围。','统一指标口径','明确统计对象、分子、分母和去重规则，让不同部门能重复计算。','核对异常记录','挑选几个业务样本回到源记录，检查统计口径和最终数值是否一致。','数据从哪里来','分别列出数据源、更新周期、归属部门与负责人。','编写指标说明','给每一个核心指标附上计算方式和一个可手算的示例。'],
 ['ops','云平台产品与方案入门','产品方案','顾言','解决方案部','把计算、网络与存储对应到业务场景，完成一份资源需求清单。','梳理业务负载','先调查应用类型、用户数量、运行时段以及上下游依赖。','建立资源清单','分别汇总计算、存储与网络需求，记录容量单位、使用周期和增长预期。','确认验收方式','把每项需求对应到可验证的场景，并与业务方共同确认通过条件。','梳理平台能力','把计算、网络、存储和管理能力逐项映射到业务需求。','完成场景分析','以新建业务系统为例，写出部署需求、依赖条件和验证步骤。'],
 ['design','从需求访谈到方案表达','产品方案','唐宁','解决方案部','练习把访谈记录整理成有依据的需求判断，并向客户解释方案。','以场景开始访谈','请访谈对象描述最近一次实际操作，记录角色、动作和遇到的困难。','将事实与判断分开','保留用户原话与观察记录，再单独写下你的解释和仍需确认的假设。','交付可验证的结论','把重点需求写成谁在什么情况下完成什么动作，并补充结果如何确认。','整理访谈材料','分别记录目标、当前流程、约束条件和相关干系人。','写一页方案摘要','用一个客户场景串联现状、目标、拟采用的能力与验收方式。']
];
const authors={cloud:'周明',ai:'陈思',team:'许晴',data:'沈远',ops:'顾言',design:'唐宁'};
const subjects=globalThis.academyServer?.subjects||['技术研发','通用能力','产品方案','运营管理'];
const depts=globalThis.academyServer?.depts||['解决方案部','研发中心','运营中心','培训中心'];
const connected=globalThis.academyServer||null;
const tags=connected?.tags||[];
const people=connected?.people||[['me','林悦','解决方案部'],['p2','赵一凡','解决方案部'],['p3','周舟','研发中心'],['p4','程远','研发中心'],['p5','方圆','运营中心'],['p6','谢宁','培训中心']];
const roles=['学员','培训管理员','部门管理员','讲师/内容作者','审计/领导只读','超级管理员'];
const day=(d=0)=>{const t=new Date();t.setTime(Date.now()+d*86400000);return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit'}).format(t)};
const mkCourse=(a,i)=>({id:a[0],art:a[0],title:a[1],category:a[2],author:a[3],dept:a[4],intro:a[5],status:'已发布',visible:'全公司',owner:'staff',date:day(-i-1),version:1,download:false,threshold:90,dwell:2,chapters:[
 {id:'v',kind:'video',title:a[6],src:'assets/'+a[0]+'.webm',duration:30},
 {id:'p',kind:'slides',title:a[12],slides:[['学习目标',a[12],a[13]],[a[6],a[7],'想一想，你在工作中遇到过哪些类似情况？'],[a[8],a[9],'请将本节方法与你熟悉的流程对应。'],['要点回顾',a[10],a[11]]]},
 {id:'e',kind:'slides',title:a[14],slides:[['练习任务',a[14],a[15]],['操作提示',a[8],a[9]],['自查与复盘',a[10],a[11]]]}
]});
const courseSeeds=topics.map(mkCourse);
const fresh=()=>({role:'培训管理员', courses:structuredClone(courseSeeds), records:{}, tasks:[
 {id:'t1',course:'ops',people:['me','p2','p3'],due:day(2),source:'解决方案部',late:true},
 {id:'t2',course:'data',people:['me','p4','p5'],due:day(5),source:'培训中心',late:true},
 {id:'t3',course:'team',people:['me','p2','p5','p6'],due:day(8),source:'培训中心',late:true}
],fav:[],notes:{},notices:[{id:'n1',title:'本期学习任务已发布',body:'请在「学习任务」中查看指派课程和截止日期。',date:day(),read:false},{id:'n2',title:'云原生架构与实践已上线',body:'本期精选课程包含集群概念讲解和发布清单练习。',date:day(-1),read:false}],touch:{},edits:{}});
const STATE_KEY='zhixu.academy.review.v1';
function seedState(){const s=fresh();
 function mark(person,id,chapter,v){s.records[[person,id,chapter].join(':')]=v}
 for(const [person,id] of [['me','cloud'],['me','ops'],['p2','ops'],['p4','data'],['p6','team']]){
  const c=s.courses.find(v=>v.id===id);
  mark(person,id,'v',{done:true,seconds:c.chapters[0].duration,position:c.chapters[0].duration,ranges:[[0,c.chapters[0].duration]],duration:c.chapters[0].duration});
  mark(person,id,'p',{page:person==='me'&&id==='ops'?0:1,times:[3,person==='me'&&id==='ops'?0:3],seconds:4,done:false});
 }
 for(const [person,id] of [['p2','team'],['p3','ops'],['p5','data'],['me','design']]){
  const c=s.courses.find(v=>v.id===id);for(const ch of c.chapters)mark(person,id,ch.id,{done:true,seconds:ch.duration||ch.slides.length*3,position:ch.duration||0,duration:ch.duration||0,page:ch.slides?ch.slides.length-1:0,times:ch.slides?.map(()=>3)||[],completedAt:day(-1)});
 }
 s.touch.cloud=2;s.touch.ops=1;return s}
