<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { academyApi } from '../api/client'
import type { ManagedAccount, AccountStatus, AccountCommand } from '../api/types'
import { accountStates, shownRoles, departmentScoped, filterAccounts, passwordHint } from '../domain/organization'
import { useSessionStore } from '../stores/session'
import PageHeader from '../components/PageHeader.vue'
import UiSearch from '../components/UiSearch.vue'
import UiHeadFilter from '../components/UiHeadFilter.vue'
import UiCell from '../components/UiCell.vue'
import UiButton from '../components/UiButton.vue'
import UiCheck from '../components/UiCheck.vue'
import UiField from '../components/UiField.vue'
import UiDialog from '../components/UiDialog.vue'
import UiDialogFooter from '../components/UiDialogFooter.vue'
import UiRowActions from '../components/UiRowActions.vue'
import UiBanner from '../components/UiBanner.vue'
import UiPagination from '../components/UiPagination.vue'
import UiSelect from '../components/UiSelect.vue'
import PersonnelTools from '../components/PersonnelTools.vue'
import OnboardingPacksDialog from '../components/OnboardingPacksDialog.vue'

const session = useSessionStore()
const state = computed(() => session.snapshot?.state)
const self = computed(() => session.snapshot?.user.id)
const depts = computed(() => session.snapshot?.depts || [])
const policies = computed(() => state.value?.rolePolicies || [])
const filters = reactive({ query: '', dept: '', role: '', status: 'current' })
const rows = computed(() => filterAccounts(state.value?.accounts || [], filters))
const page = ref(1)
const pageRows = computed(() => rows.value.slice((page.value - 1) * 12, page.value * 12))
const selected = ref<string[]>([])
const eligible = computed(() => pageRows.value.filter(u => u.status !== 'removed' && u.id !== self.value).map(u => u.id))
function select(ids: string[], checked: boolean) {
  selected.value = checked ? [...new Set([...selected.value, ...ids])] : selected.value.filter(id => !ids.includes(id))
}
watch([filters, state], () => { selected.value = [] })
watch(filters, () => { page.value = 1 })
watch(() => rows.value.length, total => { page.value = Math.min(page.value, Math.max(1, Math.ceil(total / 12))) })
const deptChoices = computed(() => [{ value: '', label: '所属部门' }, ...depts.value.map(value => ({ value, label: value }))])
const roleChoices = computed(() => [{ value: '', label: '角色' }, ...policies.value.map(policy => ({ value: policy.role, label: policy.role }))])
const statusChoices = [{ value: 'current', label: '未删除' }, { value: '', label: '全部状态' }, ...Object.entries(accountStates).map(([value, label]) => ({ value, label }))]
const dialog = ref<'edit' | 'password' | 'status' | null>(null)
const target = ref<ManagedAccount | null>(null)
const status = ref<AccountStatus>('active')
const form = reactive({ id: '', name: '', dept: '', jobTitle: '', roles: [] as string[], managedDepts: [] as string[], password: '', confirm: '' })
const showPassword = ref(false)
const busy = ref(false)
const error = ref('')
const success = ref('')
const onboardingUser = ref<{ id: string; name: string } | null>(null)
const needsDepartments = computed(() => departmentScoped(form.roles, policies.value))
const statusAction = computed(() => status.value === 'active' ? target.value?.status === 'removed' ? '恢复' : '启用' : status.value === 'removed' ? '删除' : '停用')
const title = computed(() => dialog.value === 'edit' ? target.value ? '编辑用户' : '新增用户' : dialog.value === 'password' ? '重置密码' : `${statusAction.value}账号`)
const details = { active: '账号可以使用现有密码登录。', disabled: '账号将退出登录，课程、任务与学习记录会保留。', removed: '账号将退出登录，课程、任务与学习记录会保留。可在「已删除」筛选中恢复。' }
function open(kind: 'edit' | 'password' | 'status', account: ManagedAccount | null = null, next: AccountStatus = 'active') {
  target.value = account; dialog.value = kind; status.value = next; error.value = ''; showPassword.value = false
  const dept = account?.dept || session.snapshot?.user.dept || depts.value[0] || ''
  Object.assign(form, { id: account?.id || '', name: account?.name || '', dept, jobTitle: account?.jobTitle || '', roles: [...(account?.roles || ['普通用户'])], managedDepts: [...(account?.managedDepts?.length ? account.managedDepts : [dept])], password: '', confirm: '' })
}
function close() { dialog.value = null; form.password = ''; form.confirm = '' }
function toggle(key: 'roles' | 'managedDepts', value: string, checked: boolean) {
  form[key] = checked ? [...new Set([...form[key], value])] : form[key].filter(item => item !== value)
}
async function submit() {
  if (busy.value || !dialog.value || session.error) return
  error.value = ''; success.value = ''
  if (dialog.value === 'password' && form.password !== form.confirm) { error.value = '两次填写的密码不一致。'; return }
  busy.value = true
  try {
    if (dialog.value === 'password' && target.value) await academyApi.resetPassword({ id: target.value.id, revision: target.value.revision, password: form.password })
    else if (dialog.value === 'status' && target.value) await academyApi.saveAccount({ id: target.value.id, revision: target.value.revision, status: status.value })
    else {
      const payload: AccountCommand = { id: form.id, name: form.name, dept: form.dept, jobTitle: form.jobTitle, roles: [...form.roles] }
      if (needsDepartments.value) payload.managedDepts = [...form.managedDepts]
      if (target.value) payload.revision = target.value.revision
      else payload.password = form.password
      await academyApi.saveAccount(payload)
    }
    success.value = dialog.value === 'password' ? '密码已重置。' : '账号已更新。'; close(); await session.load()
  } catch (reason) { error.value = (reason as Error).message }
  finally { busy.value = false }
}
</script>
<template>
  <PageHeader title="用户管理" description="维护账号、部门归属与角色。"><div class="actions personnel-actions" :class="{ 'has-selection': selected.length }"><PersonnelTools :ids="rows.map(u => u.id)" :selected="selected" @done="success = $event" /><UiButton primary icon="plus" :disabled="!!session.error" @click="open('edit')">新增用户</UiButton></div></PageHeader>
  <UiBanner v-if="success">{{ success }}</UiBanner>
  <section class="panel pad accounts-panel list-panel">
    <div class="sec-title"><h2>用户列表 <span class="count">{{ rows.length }}</span></h2>
      <UiCheck v-if="eligible.length" label="全选本页" :model-value="eligible.every(id => selected.includes(id))" @update:model-value="select(eligible, $event)" />
      <UiButton v-if="selected.length" @click="selected = []">清空选择</UiButton>
    </div>
    <div class="list-toolbar-actions"><UiSearch v-model="filters.query" label="搜索姓名、账号或岗位" /></div>
    <div class="list-table"><div class="tablewrap"><table class="mobile-table mobile-accounts" role="table"><thead><tr><th>姓名 / 账号</th><th><UiHeadFilter v-model="filters.dept" label="所属部门" :choices="deptChoices" :active="!!filters.dept" /></th><th><UiHeadFilter v-model="filters.role" label="角色" :choices="roleChoices" :active="!!filters.role" /></th><th><UiHeadFilter v-model="filters.status" label="状态" :choices="statusChoices" :active="filters.status !== 'current'" /></th><th>操作</th></tr></thead><tbody>
      <tr v-for="user in pageRows" :key="user.id" role="row">
        <UiCell><UiCheck v-if="eligible.includes(user.id)" class="personnel-name" :label="user.name" :model-value="selected.includes(user.id)" @update:model-value="select([user.id], $event)" /><strong v-else>{{ user.name }}</strong> <span v-if="user.id === self" class="chip neutral account-self-chip">当前账号</span><small class="account-id">{{ user.id }}</small></UiCell>
        <UiCell label="所属部门">{{ user.dept }}<small v-if="user.jobTitle" class="account-id">{{ user.jobTitle }}</small><small v-if="departmentScoped(user.roles, policies)" class="account-id">管辖 {{ (user.managedDepts || [user.dept]).join('、') }}</small></UiCell>
        <UiCell label="角色">{{ shownRoles(user.roles).join('、') }}</UiCell>
        <UiCell><span class="chip" :class="user.status === 'active' ? 'success' : user.status === 'disabled' ? 'amber' : 'neutral'">{{ accountStates[user.status] }}</span></UiCell>
        <UiCell><UiRowActions :label="user.name">
          <template v-if="user.status !== 'removed'"><UiButton icon="edit" :disabled="!!session.error" @click="open('edit', user)">编辑</UiButton>
            <UiButton v-if="state?.permissions.includes('task.assign') && user.id !== self && user.status === 'active'" icon="book" :disabled="!!session.error" @click="onboardingUser = { id: user.id, name: user.name }">指派入职包</UiButton>
            <UiButton v-if="state?.accountPassword && user.id !== self" icon="shield" :disabled="!!session.error" @click="open('password', user)">重置密码</UiButton>
          </template>
          <UiButton v-if="user.id !== self" :icon="user.status === 'active' ? 'ban' : 'check'" :disabled="!!session.error" @click="open('status', user, user.status === 'active' ? 'disabled' : 'active')">{{ user.status === 'active' ? '停用' : user.status === 'removed' ? '恢复' : '启用' }}</UiButton>
          <UiButton v-if="user.id !== self && user.status !== 'removed'" icon="trash" danger :disabled="!!session.error" @click="open('status', user, 'removed')">删除</UiButton>
        </UiRowActions></UiCell>
      </tr><tr v-if="!rows.length"><td colspan="5" class="list-none">没有符合条件的用户。</td></tr>
    </tbody></table></div><UiPagination :page="page" :total="rows.length" :page-size="12" @change="page = $event" /></div>
  </section>
  <UiDialog v-if="dialog" :title="title" :busy="busy" @close="close">
    <form @submit.prevent="submit">
      <template v-if="dialog === 'edit'">
        <div class="formgrid">
          <UiField label="登录账号"><input v-model="form.id" maxlength="80" pattern="[a-zA-Z0-9_\-]{1,80}" :readonly="!!target" required autocomplete="off" /></UiField>
          <UiField label="姓名"><input v-model="form.name" maxlength="30" required /></UiField>
          <UiField label="所属部门"><UiSelect v-model="form.dept" aria-label="所属部门" required :options="depts.map(dept => ({ value: dept, label: dept }))" /></UiField>
          <UiField label="岗位"><input v-model="form.jobTitle" maxlength="40" placeholder="用于按岗位指派" /></UiField>
        </div>
        <fieldset class="permission-options choice-grid"><legend>角色</legend><p class="footnote">可以同时担任多个角色。无论担任什么角色，都可以学习。</p><div class="choice-grid-options"><UiCheck v-for="policy in policies.filter(item => item.role !== '普通用户')" :key="policy.role" :model-value="form.roles.includes(policy.role)" :label="policy.role" :disabled="target?.id === self && policy.role === '超级管理员'" permission @update:model-value="toggle('roles', policy.role, $event)" /></div></fieldset>
        <fieldset v-if="needsDepartments" class="permission-options choice-grid"><legend>管辖部门</legend><p class="footnote">可以同时管理多个部门，不限于所属部门。</p><div class="choice-grid-options"><UiCheck v-for="dept in depts" :key="dept" :model-value="form.managedDepts.includes(dept)" :label="dept" permission @update:model-value="toggle('managedDepts', dept, $event)" /></div></fieldset>
        <div v-if="!target" class="field"><label for="vue-initial-password">初始密码</label><div class="account-password-input"><input id="vue-initial-password" v-model="form.password" :type="showPassword ? 'text' : 'password'" minlength="8" maxlength="128" autocomplete="new-password" required /><button type="button" class="linkbtn" @click="showPassword = !showPassword">{{ showPassword ? '隐藏' : '显示' }}</button></div><small>{{ passwordHint }}</small></div>
      </template>
      <template v-else-if="dialog === 'password'"><p class="meta">{{ target?.name }} · {{ target?.id }}</p><UiField label="新密码" :hint="passwordHint"><input v-model="form.password" type="password" minlength="8" maxlength="128" autocomplete="new-password" required autofocus /></UiField><UiField label="确认密码"><input v-model="form.confirm" type="password" minlength="8" maxlength="128" autocomplete="new-password" required /></UiField><p class="footnote">保存后该账号的所有会话将失效。下次使用临时密码登录时需设置新密码。</p></template>
      <div v-else class="confirmation-impact"><strong>{{ target?.name }} · {{ target?.id }}</strong><p>{{ details[status] }}</p></div>
      <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
      <UiDialogFooter :label="dialog === 'status' ? `确认${statusAction}` : dialog === 'password' ? '保存密码' : target ? '保存修改' : '创建账号'" :busy="busy" :danger="dialog === 'status' && status === 'removed'" @cancel="close" />
    </form>
  </UiDialog>
  <OnboardingPacksDialog v-if="onboardingUser" :person="onboardingUser" @close="onboardingUser = null" @assigned="success = $event; session.load()" />
</template>
