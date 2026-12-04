<script setup>
import { computed, reactive, ref, watch } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import DataTable from "../components/DataTable.vue";
import Dialog from "../components/Dialog.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import SearchField from "../components/SearchField.vue";

const states = { active: "启用", disabled: "停用", removed: "已删除" };
const passwordHint = "至少 8 位，包含大写字母、小写字母和特殊字符（如 !、@、#）。";
const columns = [
  { key: "name", label: "姓名 / 账号", minWidth: 180 },
  { key: "dept", label: "所属部门", minWidth: 140 },
  { key: "role", label: "角色", minWidth: 140 },
  { key: "status", label: "状态", width: 120 },
  { key: "actions", label: "操作", width: 120 },
];

const dialog = ref(null);
const saving = ref(false);
const error = ref("");
const showPassword = ref(false);
const form = reactive({
  id: "",
  name: "",
  dept: "",
  roles: [],
  managedDepts: [],
  password: "",
  confirm: "",
  revision: 0,
  status: "active",
});

const allowed = computed(() => {
  ui.tick;
  return window.zhixu.canManageUsers();
});

const filters = computed(() => {
  ui.tick;
  const current = window.zhixu.accountFilters;
  return {
    query: current.query || "",
    role: current.role || "",
    dept: current.dept || "",
    status: current.status ?? "current",
  };
});

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  if (!z.canManageUsers()) return { rows: [], page: 1, total: 0, policies: [], depts: [] };
  const { query, role, dept, status } = filters.value;
  const users = (z.state.accounts || []).filter((user) => {
    const roles = user.roles || [user.role];
    const roleMatch = !role || (role === "普通用户" ? roles.every((item) => item === "普通用户") : roles.includes(role));
    const statusMatch = !status || (status === "current" ? user.status !== "removed" : user.status === status);
    const text = query.trim().toLowerCase();
    return roleMatch && (!dept || user.dept === dept) && statusMatch && (!text || [user.name, user.id].some((value) => value.toLowerCase().includes(text)));
  });
  const pageSize = 12;
  const pages = Math.max(1, Math.ceil(users.length / pageSize) || 1);
  const page = Math.min(z.listPages.get("users") || 1, pages);
  z.listPages.set("users", page);
  return {
    rows: users.slice((page - 1) * pageSize, page * pageSize),
    page,
    total: users.length,
    policies: z.state.rolePolicies || [],
    depts: z.depts,
  };
});

const statusOptions = [
  { value: "current", label: "未删除" },
  { value: "all", label: "全部状态" },
  { value: "active", label: "启用" },
  { value: "disabled", label: "停用" },
  { value: "removed", label: "已删除" },
];
const statusValue = computed(() => (filters.value.status === "" ? "all" : filters.value.status));
const needsDepts = computed(() => form.roles.some((role) => window.zhixu.departmentScopedRole(role)));
const me = computed(() => window.zhixu.connected?.user.id || "");

function setFilter(key, value) {
  const next = { ...window.zhixu.accountFilters, [key]: value };
  window.zhixu.accountFilters = next;
  window.zhixu.listPages.delete("users");
  window.__zhixu.touch();
}
function setStatus(value) {
  setFilter("status", value === "all" ? "" : value);
}
function rolesOf(user) {
  return window.zhixu.shownRoles(user.roles || [user.role]).join("、");
}
function manages(user) {
  return (user.roles || []).some((role) => window.zhixu.departmentScopedRole(role));
}
function tone(status) {
  return status === "active" ? "success" : status === "disabled" ? "amber" : "neutral";
}

function openAdd() {
  error.value = "";
  showPassword.value = false;
  Object.assign(form, { id: "", name: "", dept: window.zhixu.myDept, roles: [], managedDepts: [window.zhixu.myDept], password: "", confirm: "", revision: 0, status: "active" });
  dialog.value = { kind: "edit", creating: true };
}
function openEdit(user) {
  error.value = "";
  const roles = (user.roles || [user.role]).filter((role) => role !== "普通用户");
  Object.assign(form, {
    id: user.id,
    name: user.name,
    dept: user.dept,
    roles,
    managedDepts: user.managedDepts?.length ? [...user.managedDepts] : [user.dept],
    password: "",
    confirm: "",
    revision: user.revision,
    status: user.status,
  });
  dialog.value = { kind: "edit", creating: false, user };
}
function openPassword(user) {
  error.value = "";
  showPassword.value = false;
  Object.assign(form, { id: user.id, revision: user.revision, password: "", confirm: "" });
  dialog.value = { kind: "password", user };
}
function openStatus(user, status) {
  error.value = "";
  dialog.value = { kind: "status", user, status };
}

const statusCopy = {
  active: ["启用账号", "账号可以使用现有密码登录。"],
  disabled: ["停用账号", "账号将退出登录，课程、任务与学习记录会保留。"],
  removed: ["删除账号", "账号将退出登录，课程、任务与学习记录会保留。可在「已删除」筛选中恢复。"],
};

function lockedRole(role) {
  return dialog.value?.user?.id === me.value && role === "超级管理员";
}
function toggleRole(role, checked) {
  if (lockedRole(role)) return;
  form.roles = checked ? [...new Set([...form.roles, role])] : form.roles.filter((item) => item !== role);
}
function toggleDept(dept, checked) {
  form.managedDepts = checked ? [...new Set([...form.managedDepts, dept])] : form.managedDepts.filter((item) => item !== dept);
}

async function submitEdit() {
  error.value = "";
  const creating = dialog.value.creating;
  if (creating && form.password !== form.confirm) {
    error.value = "两次填写的密码不一致。";
    return;
  }
  const values = {
    id: form.id.trim(),
    name: form.name.trim(),
    dept: form.dept,
    roles: ["普通用户", ...form.roles],
  };
  if (!creating) values.revision = form.revision;
  if (needsDepts.value) values.managedDepts = form.managedDepts;
  if (creating) values.password = form.password;
  await send(creating ? "account" : "account", values, creating ? "账号已创建" : "账号已更新");
}
async function submitPassword() {
  if (form.password !== form.confirm) {
    error.value = "两次填写的密码不一致。";
    return;
  }
  const values = { id: form.id, revision: form.revision, password: form.password };
  if (values.id === me.value) {
    saving.value = true;
    try {
      await window.zhixu.post("account-password", values);
      location.assign("/login");
    } catch (reason) {
      error.value = reason.message;
      saving.value = false;
    }
    return;
  }
  await send("account-password", values, "密码已修改");
}
async function submitStatus() {
  const status = dialog.value.status;
  const user = dialog.value.user;
  const label = status === "active" ? "账号已启用" : status === "disabled" ? "账号已停用" : "账号已删除";
  await send("account", { id: user.id, revision: user.revision, status }, label);
}
async function send(operation, values, success) {
  saving.value = true;
  error.value = "";
  try {
    await window.zhixu.post(operation, values);
    await window.zhixu.updateServerView();
    dialog.value = null;
    window.zhixu.toast(success);
  } catch (reason) {
    error.value = reason.message;
  } finally {
    saving.value = false;
  }
}

function glyph(name) {
  return window.zhixu.ic(name);
}
function showPasswordReset() {
  return Boolean(window.zhixu.state.accountPassword);
}
function goPage(page) {
  window.zhixu.listPages.set("users", page);
  window.__zhixu.touch();
}

watch(() => ui.route, () => { dialog.value = null; });
</script>

<template>
  <PageHeader title="用户管理" description="维护账号、部门归属与角色。" />
  <EmptyState v-if="!allowed" level="page" title="当前角色没有此页面的访问权限。" :action="{ label: '返回学习首页', href: '#/home' }" />
  <section v-else class="panel pad accounts-panel list-panel">
    <div class="sec-title"><h2>用户列表 <span class="count">{{ model.total }}</span></h2></div>
    <div class="list-toolbar-actions">
      <SearchField kind="list" :model-value="filters.query" label="搜索姓名或账号" placeholder="搜索姓名或账号" @update:model-value="setFilter('query', $event)" />
      <Button variant="primary" @click="openAdd"><span v-html="glyph('plus')" />新增用户</Button>
    </div>
    <div class="list-table">
      <DataTable :columns="columns" :rows="model.rows" empty="没有符合条件的用户。">
        <template #header-dept>
          <el-select class="zx-head-filter" :class="{ 'is-active': filters.dept }" :model-value="filters.dept || undefined" placeholder="所属部门" clearable aria-label="所属部门" @change="setFilter('dept', $event || '')">
            <el-option v-for="dept in model.depts" :key="dept" :label="dept" :value="dept" />
          </el-select>
        </template>
        <template #header-role>
          <el-select class="zx-head-filter" :class="{ 'is-active': filters.role }" :model-value="filters.role || undefined" placeholder="角色" clearable aria-label="角色" @change="setFilter('role', $event || '')">
            <el-option v-for="policy in model.policies" :key="policy.role" :label="policy.role" :value="policy.role" />
          </el-select>
        </template>
        <template #header-status>
          <el-select class="zx-head-filter" :class="{ 'is-active': statusValue !== 'current' }" :model-value="statusValue" aria-label="状态" @change="setStatus">
            <el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </template>
        <template #name="{ row }">
          <strong>{{ row.name }}</strong>
          <small v-if="row.id === me" class="meta">当前账号</small>
          <small class="account-id">{{ row.id }}</small>
        </template>
        <template #dept="{ row }">
          {{ row.dept }}
          <small v-if="manages(row)" class="account-id">管辖 {{ (row.managedDepts || [row.dept]).join("、") }}</small>
        </template>
        <template #role="{ row }">{{ rolesOf(row) }}</template>
        <template #status="{ row }"><Badge :text="states[row.status]" :tone="tone(row.status)" /></template>
        <template #actions="{ row }">
          <el-dropdown trigger="click" popper-class="zx-menu">
            <button type="button" class="btn row-action-trigger">更多<span v-html="glyph('down')" /></button>
            <template #dropdown>
              <el-dropdown-menu>
                <template v-if="row.status !== 'removed'">
                  <el-dropdown-item @click="openEdit(row)">编辑</el-dropdown-item>
                  <el-dropdown-item v-if="showPasswordReset()" @click="openPassword(row)">重置密码</el-dropdown-item>
                  <el-dropdown-item v-if="row.id !== me" @click="openStatus(row, row.status === 'active' ? 'disabled' : 'active')">{{ row.status === "active" ? "停用" : "启用" }}</el-dropdown-item>
                  <el-dropdown-item v-if="row.id !== me" class="is-danger" @click="openStatus(row, 'removed')">删除</el-dropdown-item>
                </template>
                <el-dropdown-item v-else-if="row.id !== me" @click="openStatus(row, 'active')">恢复</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
      </DataTable>
      <Pagination :page="model.page" :page-size="12" :total="model.total" unit="人" label="用户分页" @update:page="goPage" />
    </div>
  </section>

  <Dialog :open="dialog?.kind === 'edit'" :title="dialog?.creating ? '新增用户' : '编辑用户'" @close="dialog = null">
    <div class="formgrid">
      <label class="field">登录账号<input v-model="form.id" maxlength="80" autocomplete="off" :readonly="!dialog?.creating" :required="dialog?.creating"></label>
      <label class="field">姓名<input v-model="form.name" maxlength="30" required></label>
      <label class="field">所属部门
        <select v-model="form.dept" required>
          <option v-for="dept in model.depts" :key="dept">{{ dept }}</option>
        </select>
      </label>
    </div>
    <fieldset class="permission-options choice-grid">
      <legend>角色</legend>
      <p class="footnote">可以同时担任多个角色。无论担任什么角色，都可以学习。</p>
      <div class="choice-grid-options">
        <label v-for="policy in model.policies.filter((item) => item.role !== '普通用户')" :key="policy.role" class="permission-option">
          <input type="checkbox" :checked="form.roles.includes(policy.role) || lockedRole(policy.role)" :disabled="lockedRole(policy.role)" @change="toggleRole(policy.role, $event.target.checked)">
          <span><strong>{{ policy.role }}</strong></span>
        </label>
      </div>
    </fieldset>
    <fieldset v-show="needsDepts" class="permission-options choice-grid">
      <legend>管辖部门</legend>
      <p class="footnote">可以同时管理多个部门，不限于所属部门。</p>
      <div class="choice-grid-options">
        <label v-for="dept in model.depts" :key="dept" class="permission-option">
          <input type="checkbox" :checked="form.managedDepts.includes(dept)" @change="toggleDept(dept, $event.target.checked)">
          <span><strong>{{ dept }}</strong></span>
        </label>
      </div>
    </fieldset>
    <div v-if="dialog?.creating" class="field">
      <label for="initial-password">初始密码</label>
      <div class="account-password-input">
        <input id="initial-password" v-model="form.password" :type="showPassword ? 'text' : 'password'" minlength="8" maxlength="128" autocomplete="new-password" aria-describedby="initial-password-hint">
        <button type="button" class="linkbtn" @click="showPassword = !showPassword">{{ showPassword ? "隐藏" : "显示" }}</button>
      </div>
      <small id="initial-password-hint">{{ passwordHint }}</small>
      <label class="field">确认密码<input v-model="form.confirm" type="password" minlength="8" maxlength="128" autocomplete="new-password"></label>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <template #footer>
      <div class="actions account-form-actions">
        <Button variant="secondary" @click="dialog = null">取消</Button>
        <Button variant="primary" :disabled="saving" @click="submitEdit">{{ dialog?.creating ? "创建账号" : "保存修改" }}</Button>
      </div>
    </template>
  </Dialog>

  <Dialog :open="dialog?.kind === 'password'" title="重置密码" @close="dialog = null">
    <p class="meta">{{ dialog?.user.name }} · {{ dialog?.user.id }}</p>
    <label class="field">新密码<input v-model="form.password" type="password" minlength="8" maxlength="128" autocomplete="new-password"></label>
    <p class="footnote">{{ passwordHint }}</p>
    <label class="field">确认密码<input v-model="form.confirm" type="password" minlength="8" maxlength="128" autocomplete="new-password"></label>
    <p class="footnote">保存后该账号需要使用新密码重新登录。</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <template #footer>
      <div class="actions account-form-actions">
        <Button variant="secondary" @click="dialog = null">取消</Button>
        <Button variant="primary" :disabled="saving" @click="submitPassword">保存密码</Button>
      </div>
    </template>
  </Dialog>

  <Dialog :open="dialog?.kind === 'status'" :title="statusCopy[dialog?.status]?.[0] || ''" @close="dialog = null">
    <div class="confirmation-impact">
      <strong>{{ dialog?.user.name }} · {{ dialog?.user.id }}</strong>
      <p>{{ statusCopy[dialog?.status]?.[1] }}</p>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <template #footer>
      <div class="actions account-form-actions">
        <Button variant="secondary" @click="dialog = null">取消</Button>
        <Button :variant="dialog?.status === 'removed' ? 'primary' : 'primary'" :danger="dialog?.status === 'removed'" :disabled="saving" @click="submitStatus">
          确认{{ dialog?.status === "removed" ? "删除" : dialog?.status === "disabled" ? "停用" : dialog?.user?.status === "removed" ? "恢复" : "启用" }}
        </Button>
      </div>
    </template>
  </Dialog>
</template>
