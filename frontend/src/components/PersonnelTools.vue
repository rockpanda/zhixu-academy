<script setup lang="ts">
import { computed, ref } from 'vue'
import { academyApi } from '../api/client'
import type { PersonnelSource, PersonnelPreview, WindowsRosterRow } from '../api/types'
import { useSessionStore } from '../stores/session'
import WindowsRoster from './WindowsRoster.vue'
import UiButton from './UiButton.vue'
import UiDialog from './UiDialog.vue'
import UiField from './UiField.vue'
import UiSelect from './UiSelect.vue'
import UiBanner from './UiBanner.vue'
import UiDialogFooter from './UiDialogFooter.vue'

const props = defineProps<{ ids: string[]; selected: string[] }>()
const emit = defineEmits<{ done: [message: string] }>()
const session = useSessionStore()
const mode = ref<'import' | 'batch' | 'export'>()
const busy = ref(false)
const error = ref('')
const file = ref<File>()
const format = ref('学堂模板')
const windows = computed(() => format.value === 'Windows 本地用户')
const roster = ref<WindowsRosterRow[]>()
const picked = ref<Record<string, string>>({})
const ready = computed(() => Object.keys(picked.value).length > 0 && Object.values(picked.value).every(Boolean))
const field = ref('部门')
const value = ref('')
const preview = ref<PersonnelPreview>()
const source = ref<PersonnelSource>({})
const changes = computed(() => preview.value?.rows.filter(r => ['新增', '更新'].includes(r.action)) || [])
const errors = computed(() => preview.value?.rows.filter(r => r.action === '错误') || [])
const choices = (values: string[]) => values.map(value => ({ value, label: value }))
const options = computed(() => choices(field.value === '部门' ? session.snapshot?.depts || []
  : field.value === '角色' ? session.snapshot?.state.rolePolicies?.map(p => p.role) || [] : ['启用', '停用']))
const disabled = computed(() => !!session.error || busy.value)
function reset() {
  error.value = ''
  roster.value = undefined
  picked.value = {}
  file.value = undefined
  preview.value = undefined
  source.value = {}
  value.value = ''
  field.value = '部门'
}
function back() {
  if (!roster.value) return reset()
  preview.value = undefined
  error.value = ''
}
function close() { reset(); format.value = '学堂模板'; mode.value = undefined }
async function download(template: boolean) {
  busy.value = true
  error.value = ''
  try {
    const ids = props.selected.length ? props.selected : props.ids
    const { content } = await academyApi.personnelFile(template ? undefined : ids)
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([Uint8Array.from(atob(content), c => c.charCodeAt(0))]))
    link.download = template ? '人员导入模板.xlsx' : '用户列表.xlsx'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 30000)
  } catch (e) {
    if (!template) mode.value = 'export'
    error.value = (e as Error).message
  } finally { busy.value = false }
}
function readFile(input: File) {
  if (input.size > 2 * 1024 ** 2) throw new Error('文件超过 2 MB，请分批导入。')
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',')[1])
    reader.onerror = () => reject(new Error('读取失败，请重新选择文件。'))
    reader.readAsDataURL(input)
  })
}
async function submit() {
  if (disabled.value) return
  error.value = ''
  busy.value = true
  try {
    if (!preview.value) {
      if (mode.value === 'batch') {
        source.value = { ids: props.selected, batch: { [field.value]: value.value } }
      } else if (roster.value) {
        source.value.windows = { ...picked.value }
      } else {
        const content = await readFile(file.value!)
        source.value = { content }
        if (windows.value) {
          roster.value = (await academyApi.windowsList(content)).rows
          return
        }
      }
      preview.value = await academyApi.personnelPreview(source.value)
    } else {
      await academyApi.personnelApply(source.value, preview.value.token)
      const added = changes.value.filter(r => r.action === '新增').length
      emit('done', `已新增 ${added} 人，更新 ${changes.value.length - added} 人。${added ? '请为新用户重置密码后再通知登录。' : ''}`)
      close()
      await session.load()
    }
  } catch (e) { error.value = (e as Error).message }
  finally { busy.value = false }
}
</script>
<template>
  <UiButton v-if="selected.length" :disabled="disabled" @click="mode = 'batch'">批量修改（{{ selected.length }}）</UiButton>
  <UiButton :disabled="disabled" @click="mode = 'import'">导入人员</UiButton>
  <UiButton :disabled="disabled || !ids.length" @click="download(false)">{{ selected.length ? '导出所选' : '导出列表' }}</UiButton>
  <UiDialog v-if="mode" :title="mode === 'export' ? '导出失败' : preview ? '核对人员变更' : mode === 'batch' ? '批量修改' : '导入人员'" :busy="busy" @close="close">
    <form class="personnel-form" @submit.prevent="submit">
      <template v-if="preview">
        <div class="actions"><strong>变更 {{ changes.length }} 人</strong><span>跳过 {{ preview.rows.length - changes.length - errors.length }} 人</span>
          <UiButton :disabled="busy" @click="back">返回修改</UiButton></div>
        <UiBanner v-if="errors.length" tone="danger">有 {{ errors.length }} 行错误，整批未写入。请修正后重新预览。</UiBanner>
        <UiBanner v-else-if="changes.some(r => r.action === '新增')">新账号使用随机密码。请在用户列表中重置密码后通知本人登录。</UiBanner>
        <div class="ui-surface personnel-preview">
          <div v-for="row in preview.rows" :key="row.line">
            <span class="chip" :class="row.action === '错误' ? 'amber' : row.action === '跳过' ? 'neutral' : 'success'">{{ row.action }}</span>
            <div><strong>{{ row.name }} · {{ row.id }}</strong><small>{{ row.detail }}</small></div>
            <small>第 {{ row.line }} 行</small>
          </div>
        </div>
      </template>
      <WindowsRoster v-else-if="roster" v-model="picked" :rows="roster" :departments="session.snapshot?.depts || []" :busy="busy" @restart="reset" />
      <template v-else-if="mode === 'import'">
        <UiField label="导入来源"><UiSelect v-model="format" :disabled="busy" aria-label="导入来源" :options="choices(['学堂模板', 'Windows 本地用户'])" @update:model-value="reset" /></UiField>
        <div v-if="!windows" class="actions"><UiButton :disabled="busy" @click="download(true)">下载 Excel 模板</UiButton><span>每次最多 200 人</span></div>
        <UiField label="人员文件" :hint="windows ? '支持制表符分隔的 TXT 或 CSV，最多 200 人，最大 2 MB。' : '支持 XLSX 或 UTF-8 CSV，最大 2 MB。'">
          <input :key="format" type="file" :accept="windows ? '.txt,.csv' : '.xlsx,.csv'" :disabled="busy" @change="file = ($event.target as HTMLInputElement).files?.[0]" />
        </UiField>
        <UiBanner v-if="windows">在 Windows「本地用户和组」的「用户」列表中导出名称、全名、描述，可附加启用列。按描述匹配部门，仅新增普通用户，不同步密码。</UiBanner>
        <UiBanner v-else>按账号匹配。新增请填写姓名和已有部门，默认角色为普通用户。更新时空白字段保留原值，填写角色将替换原角色，多项用“、”分隔。请勿填写密码。</UiBanner>
      </template>
      <template v-else-if="mode === 'batch'">
        <strong>已选 {{ selected.length }} 人</strong>
        <UiField label="修改项目"><UiSelect v-model="field" aria-label="修改项目" :options="choices(['部门','角色','状态'])" @update:model-value="value = ''" /></UiField>
        <UiField :label="'新' + field"><UiSelect v-model="value" :aria-label="'新' + field" :options="options" placeholder="请选择" /></UiField>
        <UiBanner v-if="field === '角色'" tone="warn">替换原角色，保留普通用户身份。请在预览中核对管辖部门。</UiBanner>
      </template>
      <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
      <UiDialogFooter v-if="mode !== 'export'" :label="preview ? '确认变更' : windows && !roster ? '读取清单' : '预览变更'" :busy="busy" :disabled="preview ? !!errors.length || !changes.length : mode === 'batch' ? !value : roster ? !ready : !file" @cancel="close" />
    </form>
  </UiDialog>
</template>
