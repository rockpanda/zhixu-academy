<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { academyApi } from '../api/client'
import type { RoleScope } from '../api/types'
import { permissionOptions, roleNotes } from '../domain/organization'
import { useSessionStore } from '../stores/session'
import PageHeader from '../components/PageHeader.vue'
import UiCheck from '../components/UiCheck.vue'
import UiButton from '../components/UiButton.vue'
import UiIcon from '../components/UiIcon.vue'
import UiBanner from '../components/UiBanner.vue'
import UiSelect from '../components/UiSelect.vue'
const session = useSessionStore()
const route = useRoute()
const router = useRouter()
const scopes = [
  { value: 'all', label: '全公司' },
  { value: 'department', label: '管辖部门' },
  { value: 'own', label: '本人范围' },
]
const fixedOptions = [...permissionOptions, { value: 'user.manage', label: '管理用户与角色', detail: '维护账号和配置角色权限' }]
const policies = computed(() => session.snapshot?.state.rolePolicies || [])
const policy = computed(() => policies.value.find(item => item.role === route.params.role) || policies.value[0])
const fixed = computed(() => policy.value?.role === '超级管理员')
const scope = ref<RoleScope>('own')
const permissions = ref<string[]>([])
const revision = ref(0)
const busy = ref(false)
const error = ref('')
const success = ref('')
watch(policy, value => { if (value) { scope.value = value.scope; permissions.value = [...value.permissions]; revision.value = value.revision; error.value = ''; success.value = '' } }, { immediate: true })
function toggle(value: string, checked: boolean) { permissions.value = checked ? [...permissions.value, value] : permissions.value.filter(item => item !== value) }
async function save() {
  if (!policy.value || fixed.value || busy.value || session.error) return
  const role = policy.value.role; busy.value = true; error.value = ''; success.value = ''
  try { await academyApi.saveRole({ role, scope: scope.value, permissions: [...permissions.value], revision: revision.value }); await session.load(); if (policy.value?.role === role) success.value = '角色权限已保存。' }
  catch (reason) { if (policy.value?.role === role) error.value = (reason as Error).message }
  finally { busy.value = false }
}
</script>
<template>
  <PageHeader title="角色权限" description="按角色配置功能权限和数据范围。所有账号都具有普通用户的学习权限。" />
  <div v-if="policy" class="policy-page">
    <nav class="tabbar policy-tabs" aria-label="选择角色">
      <RouterLink v-for="item in policies" :key="item.role"
        class="tab" :class="{ sel: item.role === policy.role }"
        :aria-current="item.role === policy.role ? 'page' : undefined"
        :to="{ name: 'roles', params: { role: item.role } }">{{ item.role }}</RouterLink>
    </nav>
    <div class="policy-picker">
      <UiSelect :model-value="policy.role" aria-label="选择角色"
        :options="policies.map(item => ({ value: item.role, label: item.role }))"
        @update:model-value="router.push({ name: 'roles', params: { role: $event } })" />
    </div>

    <form class="panel pad policy-editor" :aria-label="`${policy.role}权限`" @submit.prevent="save">
      <div class="policy-head">
        <div>
          <div class="policy-title">
            <h2>{{ policy.role }}</h2>
            <span v-if="fixed" class="chip neutral"><UiIcon name="shield" />固定权限</span>
          </div>
          <p class="footnote">{{ roleNotes[policy.role] }}</p>
        </div>
        <div class="policy-scope">
          <span>数据范围</span>
          <strong v-if="fixed">{{ scopes.find(item => item.value === scope)?.label }}</strong>
          <UiSelect v-else :model-value="scope" aria-label="数据范围" :disabled="busy"
            :options="scopes" align="right" @update:model-value="scope = $event as RoleScope" />
        </div>
      </div>
      <p v-if="!fixed" class="footnote policy-hint">数据范围仅对当前角色生效。管辖部门按「用户管理」中勾选的部门计算。</p>
      <div class="policy-columns" aria-hidden="true"><span>功能权限</span><span>权限说明</span><span>{{ fixed ? '授权状态' : '启用' }}</span></div>
      <ul v-if="fixed" class="policy-grants" aria-label="功能权限">
        <li v-for="item in fixedOptions" :key="item.value">
          <strong>{{ item.label }}</strong>
          <small>{{ item.detail }}</small>
          <span class="policy-status">
            <template v-if="item.value === 'user.manage' || permissions.includes(item.value)">
              <UiIcon name="check" />已授权
            </template>
            <template v-else>未授权</template>
          </span>
        </li>
      </ul>
      <fieldset v-else class="policy-controls" :disabled="busy" aria-label="功能权限">
        <UiCheck v-for="option in permissionOptions" :key="option.value"
          :model-value="permissions.includes(option.value)" :label="option.label" :detail="option.detail"
          permission @update:model-value="toggle(option.value, $event)" />
      </fieldset>
      <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
      <UiBanner v-if="success">{{ success }}</UiBanner>
      <div v-if="!fixed" class="actions policy-save">
        <UiButton primary type="submit" :disabled="busy || !!session.error">{{ busy ? '正在保存…' : '保存权限' }}</UiButton>
      </div>
    </form>
  </div>
</template>
