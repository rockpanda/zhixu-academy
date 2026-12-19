<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { academyApi } from '../api/client'
import type { RoleScope } from '../api/types'
import { permissionOptions, roleNotes } from '../domain/organization'
import { useSessionStore } from '../stores/session'
import PageHeader from '../components/PageHeader.vue'
import UiField from '../components/UiField.vue'
import UiCheck from '../components/UiCheck.vue'
import UiButton from '../components/UiButton.vue'
import UiIcon from '../components/UiIcon.vue'
import UiBanner from '../components/UiBanner.vue'
import UiSelect from '../components/UiSelect.vue'
const session = useSessionStore()
const route = useRoute()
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
  <PageHeader title="角色权限" description="配置各角色可操作的功能与数据范围。普通用户是所有人的学习身份。" />
  <div v-if="policy" class="role-settings">
    <nav class="panel role-list" aria-label="选择角色"><RouterLink v-for="item in policies" :key="item.role" :to="{ name: 'roles', params: { role: item.role } }" class="role-link" :aria-current="item.role === policy.role ? 'page' : undefined"><UiIcon name="shield" /><span>{{ item.role }}</span><UiIcon name="chevr" /></RouterLink></nav>
    <section class="panel pad" :aria-label="`${policy.role}权限`"><div class="sec-title"><h2>{{ policy.role }}</h2><span v-if="fixed" class="chip neutral">固定权限</span></div>
      <form @submit.prevent="save">
        <p class="footnote">{{ roleNotes[policy.role] }}</p>
        <UiField label="数据范围"><UiSelect :model-value="scope" aria-label="数据范围" :disabled="fixed || busy" :options="[{ value: 'all', label: '全公司' }, { value: 'department', label: '管辖部门' }, { value: 'own', label: '本人范围' }]" @update:model-value="scope = $event as RoleScope" /></UiField>
        <p v-if="!fixed" class="footnote">数据范围只作用于这个角色，不会放大同一账号上的其他角色。管辖部门按用户管理里勾选的部门计算。</p>
        <fieldset class="permission-options" :disabled="fixed || busy"><legend>功能权限</legend>
          <UiCheck v-for="option in permissionOptions" :key="option.value" :model-value="permissions.includes(option.value)" :label="option.label" :detail="option.detail" permission @update:model-value="toggle(option.value, $event)" />
          <UiCheck v-if="fixed" :model-value="true" label="管理用户与角色" detail="维护账号和配置角色权限" permission disabled />
        </fieldset>
        <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner><UiBanner v-if="success">{{ success }}</UiBanner>
        <div v-if="!fixed" class="actions account-form-actions"><UiButton primary type="submit" :disabled="busy || !!session.error">{{ busy ? '正在保存…' : '保存权限' }}</UiButton></div>
      </form>
    </section>
  </div>
</template>
