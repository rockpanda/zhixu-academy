<script setup lang="ts">
import { computed } from 'vue'
import type { WindowsRosterRow } from '../api/types'
import UiBanner from './UiBanner.vue'
import UiCheck from './UiCheck.vue'
import UiSelect from './UiSelect.vue'
import UiButton from './UiButton.vue'

const props = defineProps<{ rows: WindowsRosterRow[]; departments: string[]; busy: boolean }>()
const picked = defineModel<Record<string, string>>({ required: true })
defineEmits<{ restart: [] }>()
const choices = computed(() => props.departments.map(value => ({ value, label: value })))
const matched = computed(() => props.rows.filter(r => !r.reason && r.dept))
function toggle(row: WindowsRosterRow, checked: boolean) {
  const next = { ...picked.value }
  if (checked) next[row.line] = row.dept
  else delete next[row.line]
  picked.value = next
}
function selectMatched() {
  const next = { ...picked.value }
  for (const row of matched.value) next[row.line] ||= row.dept
  picked.value = next
}
</script>
<template>
  <div class="actions">
    <strong>已选 {{ Object.keys(picked).length }} / {{ rows.length }} 人</strong>
    <UiButton :disabled="busy || !matched.length" @click="selectMatched">勾选匹配部门的人员</UiButton>
    <UiButton :disabled="busy" @click="$emit('restart')">换文件</UiButton>
  </div>
  <UiBanner v-if="rows.some(r => r.enabled === undefined)" tone="warn">清单没有启用状态，请核对并排除已停用账号和服务账号。</UiBanner>
  <div class="ui-surface windows-roster">
    <div v-for="row in rows" :key="row.line">
      <div>
        <UiCheck :label="row.id || '无账号'" :disabled="busy || !!row.reason" :model-value="row.line in picked" @update:model-value="toggle(row, $event)" />
        <small>{{ row.name !== row.id ? row.name + ' · ' : '' }}{{ row.description || '无描述' }}</small>
      </div>
      <small v-if="row.reason">{{ row.reason }}</small>
      <UiSelect v-else-if="row.line in picked" v-model="picked[row.line]" :disabled="busy" :aria-label="row.id + ' 的部门'" :options="choices" placeholder="请选择部门" />
      <span v-else class="chip neutral">{{ row.dept || '待选部门' }}</span>
    </div>
  </div>
</template>
