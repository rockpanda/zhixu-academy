<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import PageHeader from "../components/PageHeader.vue";
import { icon } from "../icons.js";

const notes = {
  超级管理员: "管理全校区的账号、部门、课程、任务和系统设置。",
  培训管理员: "面向全公司安排培训，可以维护课程、指派任务、查看报表和发布公告。",
  部门管理员: "管理所辖部门的课程、任务和报表。管辖哪些部门，在用户管理里勾选，可以跨部门。",
  普通用户: "所有账号都有的学习身份。没有其他角色时，账号显示为普通用户。",
  审计只读: "查看和导出学习报表。默认不能修改课程、任务或账号。",
};
const scopes = [
  ["all", "全公司"],
  ["department", "管辖部门"],
  ["own", "本人范围"],
];
const permissions = [
  ["course.edit", "编辑课程", "新建、修改课程和上传视频、PPT 课件"],
  ["course.publish", "发布与上下架", "审核、发布、下架及重新上架课程"],
  ["task.assign", "指派与催办", "创建必修任务、查看任务进度及催办"],
  ["report.view", "查看与导出报表", "查看授权范围内的学习记录和完成率"],
];

function roleHref(role) {
  return window.zhixu.href("roles", role);
}

const model = computed(() => {
  ui.tick;
  const policies = window.zhixu.state.rolePolicies || [];
  const policy = policies.find((item) => item.role === ui.id) || policies[0];
  return { policies, policy, fixed: policy?.role === "超级管理员" };
});
</script>

<template>
  <PageHeader v-if="model.policy" title="角色权限" description="配置各角色可操作的功能与数据范围。普通用户是所有人的学习身份。" />
  <div v-if="model.policy" class="role-settings">
    <nav class="panel role-list" aria-label="选择角色">
      <a v-for="item in model.policies" :key="item.role" :href="roleHref(item.role)" class="role-link" :aria-current="item === model.policy ? 'page' : undefined">
        <span v-html="icon('shield')" /><span>{{ item.role }}</span><span v-html="icon('chevr')" />
      </a>
    </nav>
    <section class="panel pad" :aria-label="`${model.policy.role}权限`">
      <div class="sec-title">
        <h2>{{ model.policy.role }}</h2>
        <Badge v-if="model.fixed" text="固定权限" tone="neutral" />
      </div>
      <form id="role-form">
        <input type="hidden" name="role" :value="model.policy.role">
        <input type="hidden" name="revision" :value="model.policy.revision">
        <p class="footnote">{{ notes[model.policy.role] || "" }}</p>
        <label class="field">数据范围
          <select name="scope" :disabled="model.fixed" :value="model.policy.scope">
            <option v-for="[value, label] in scopes" :key="value" :value="value">{{ label }}</option>
          </select>
        </label>
        <p v-if="!model.fixed" class="footnote">数据范围只作用于这个角色，不会放大同一账号上的其他角色。管辖部门按用户管理里勾选的部门计算。</p>
        <fieldset class="permission-options" :disabled="model.fixed">
          <legend>功能权限</legend>
          <label v-for="[value, label, detail] in permissions" :key="value" class="permission-option">
            <input type="checkbox" name="permissions" :value="value" :checked="model.policy.permissions.includes(value)">
            <span><strong>{{ label }}</strong><small>{{ detail }}</small></span>
          </label>
          <label v-if="model.fixed" class="permission-option">
            <input type="checkbox" checked disabled>
            <span><strong>管理用户与角色</strong><small>维护账号和配置角色权限</small></span>
          </label>
        </fieldset>
        <p v-if="!model.fixed" class="error" role="alert" hidden></p>
        <div v-if="!model.fixed" class="actions account-form-actions">
          <button type="submit" class="btn primary">保存权限</button>
        </div>
      </form>
    </section>
  </div>
</template>
