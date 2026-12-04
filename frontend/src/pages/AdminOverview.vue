<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import StatCard from "../components/StatCard.vue";
import { icon } from "../icons.js";

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  if (!z.hasManagementWorkspace()) return { allowed: false };
  const managed = z.canEdit() ? z.state.courses.filter(z.scope) : [];
  const pending = z.canPublish() ? managed.filter((course) => (z.state.edits[course.id] || course).status === "待审核") : [];
  const tasks = z.canAssign() ? z.scopedTasks() : [];
  const due = tasks.filter((task) => z.days(task) < 0 && task.people.some((person) => !z.taskDone(task, person)));
  const report = z.canReport() ? z.unfilteredReport() : null;
  const completed = report?.pairs.filter((pair) => pair.done).length || 0;
  const hours = report ? new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 1 }).format(report.items.reduce((sum, item) => sum + item.sec, 0) / 3600) : "";
  const stats = report ? [
    { label: "必修完成率", value: z.percent(completed, report.pairs.length), icon: "chart", href: "#/reports", detail: report.pairs.length ? `已完成 ${completed} / ${report.pairs.length} 人次` : "暂无必修指派" },
    { label: "学习人数", value: new Set(report.items.filter((item) => item.started).map((item) => item.p[0])).size, icon: "people", href: "#/reports", detail: "有学习记录的学员" },
    { label: "课程完成人次", value: report.items.filter((item) => item.pct === 100).length, icon: "book", href: "#/reports", detail: "按学员与课程计数" },
    { label: "累计学习时长", value: hours, icon: "clock", href: "#/reports", detail: "小时" },
  ] : [
    ...(z.canEdit() ? [{ label: "已发布课程", value: managed.filter((course) => course.status === "已发布").length, icon: "book", href: "#/editor", detail: "门" }] : []),
    ...(z.canAssign() ? [{ label: "已指派任务", value: tasks.length, icon: "assign", href: "#/assign", detail: "项" }] : []),
  ];
  const departments = report ? [...new Set(report.ps.map((person) => person[2]))].map((dept) => {
    const assigned = report.pairs.filter((pair) => pair.p[2] === dept);
    const done = assigned.filter((pair) => pair.done).length;
    return { dept, assigned: assigned.length, done, rate: assigned.length ? Math.round(100 * done / assigned.length) : 0 };
  }).filter((row) => row.assigned).sort((a, b) => a.rate - b.rate || b.assigned - a.assigned).slice(0, 5) : [];
  const groups = [
    ["教学", [
      ["editor", "课程管理", "ppt", z.canEdit()],
      ["assign", "任务指派", "assign", z.canAssign()],
      ["reports", "学习报表", "chart", z.canReport()],
      ["resources", "资源库", "folder", z.platformEnabled() && z.canEdit()],
    ]],
    ["组织", [
      ["departments", "部门管理", "people", z.canManageDepartments()],
      ["users", "用户管理", "user", z.canManageUsers()],
      ["roles", "角色权限", "shield", z.canManageUsers()],
    ]],
    ["系统", [
      ["operations", "运营管理", "notice", z.canOperate()],
      ["site-settings", "全站设置", "settings", z.canManageUsers() && z.isSuperAdmin()],
      ["dingtalk", "钉钉设置", "people", z.isSuperAdmin()],
      ["audit", "操作日志", "clock", z.isSuperAdmin()],
    ]],
  ].map(([title, items]) => [title, items.filter((item) => item[3])]).filter(([, items]) => items.length);
  return {
    allowed: true,
    dept: z.myDept,
    role: z.roleLabel(),
    canAssign: z.canAssign(),
    canPublish: z.canPublish(),
    report: Boolean(report),
    stats,
    due: [...due].sort((a, b) => a.due.localeCompare(b.due)).slice(0, 3).map((task) => ({
      id: task.id,
      title: z.course(task.course)?.title || "课程",
      due: task.due,
      left: task.people.filter((id) => !z.taskDone(task, id)).length,
    })),
    dueCount: due.length,
    pending: pending.slice(0, 3).map((course) => ({
      id: course.id,
      title: (z.state.edits[course.id] || course).title,
      dept: course.dept,
      href: z.href("editor", course.id, "detail"),
    })),
    pendingCount: pending.length,
    departments,
    groups,
    published: managed.filter((course) => course.status === "已发布").length,
    activeAccounts: (z.state.accounts || []).filter((user) => user.status === "active").length,
  };
});
</script>

<template>
  <EmptyState v-if="!model.allowed" level="page" title="当前角色没有此页面的访问权限。" :action="{ label: '返回学习首页', href: '#/home' }" />
  <template v-else>
    <PageHeader title="管理概览" :description="`${model.dept} · ${model.role}`">
      <div class="actions">
        <Button v-if="model.canAssign" variant="primary" data-act="assign-new"><span v-html="icon('plus')" />指派任务</Button>
        <Button variant="secondary" href="#/home"><span v-html="icon('book')" />进入学习空间</Button>
      </div>
    </PageHeader>
    <div class="admin-overview">
      <section v-if="model.stats.length" class="overview-stats" aria-label="培训统计">
        <StatCard
          v-for="(item, index) in model.stats"
          :key="item.label"
          kind="overview"
          :lead="index === 0"
          :label="item.label"
          :value="item.value"
          :detail="item.detail"
          :icon-name="item.icon"
          :href="item.href"
        />
      </section>
      <div v-if="model.canPublish || model.canAssign || model.report" class="overview-work">
        <section v-if="model.canPublish || model.canAssign" class="panel pad overview-inbox">
          <div class="sec-title"><h2>待处理事项</h2><span class="count">{{ model.dueCount + model.pendingCount }}</span></div>
          <button v-for="item in model.due" :key="item.id" type="button" class="overview-item" data-act="track" :data-id="item.id">
            <span class="queue-tag late">已逾期</span>
            <span><b>{{ item.title }}</b><small>{{ item.due }} 截止 · {{ item.left }} 人未完成</small></span>
            <span v-html="icon('chevr')" />
          </button>
          <a v-for="item in model.pending" :key="item.id" class="overview-item" :href="item.href">
            <span class="queue-tag">待审核</span>
            <span><b>{{ item.title }}</b><small>{{ item.dept }}</small></span>
            <span v-html="icon('chevr')" />
          </a>
          <p v-if="!model.due.length && !model.pending.length" class="overview-empty">当前待办已清空</p>
          <div class="overview-footer">
            <a v-if="model.canAssign" href="#/assign">任务管理 <span v-html="icon('chevr')" /></a>
            <a v-if="model.canPublish" href="#/editor">课程管理 <span v-html="icon('chevr')" /></a>
          </div>
        </section>
        <section v-if="model.report" class="panel pad overview-ranking">
          <div class="sec-title"><h2>部门完成率</h2><Button variant="text" href="#/reports">报表<span v-html="icon('chevr')" /></Button></div>
          <div v-for="row in model.departments" :key="row.dept" class="dept-result">
            <span>{{ row.dept }}</span>
            <small>{{ row.done }} / {{ row.assigned }} 人次</small>
            <b>{{ row.rate }}%</b>
            <span class="track"><i :style="{ width: row.rate + '%' }" /></span>
          </div>
          <p v-if="!model.departments.length" class="overview-empty">指派必修任务后，这里会显示各部门的完成情况。</p>
        </section>
      </div>
      <section v-if="model.groups.length" class="panel pad overview-shortcuts">
        <div class="sec-title"><h2>管理入口</h2></div>
        <div class="overview-groups">
          <div v-for="[title, items] in model.groups" :key="title">
            <h3>{{ title }}</h3>
            <a v-for="[route, label, iconName] in items" :key="route" :href="`#/${route}`">
              <span v-html="icon(iconName)" />
              <span>{{ label }}</span>
              <small v-if="route === 'users'">{{ model.activeAccounts }} 个启用账号</small>
              <small v-else-if="route === 'editor'">{{ model.published }} 门已发布</small>
            </a>
          </div>
        </div>
      </section>
    </div>
  </template>
</template>
