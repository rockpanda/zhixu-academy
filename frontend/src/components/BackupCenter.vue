<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { academyApi, type BackupPoint, type BackupSettings, type BackupStatus } from '../api/client'
import UiBanner from './UiBanner.vue'
import UiButton from './UiButton.vue'
import UiCheck from './UiCheck.vue'
import UiDialog from './UiDialog.vue'
import UiDialogFooter from './UiDialogFooter.vue'
import UiField from './UiField.vue'
import UiPagination from './UiPagination.vue'
import UiSelect from './UiSelect.vue'

const state = ref<BackupStatus>()
const draft = ref<BackupSettings>()
const confirming = ref<BackupPoint>()
const busy = ref(false)
const error = ref('')
const feedback = ref('')
const page = ref(1)
const visible = computed(() => state.value?.history.slice((page.value - 1)*6, page.value*6) ?? [])
const hasLegacy = computed(() => state.value?.history.some(p => p.encrypted))
const intervals = [15,30,60,1440].map(value => ({ value, label: value === 1440 ? '每天' : value === 60 ? '每小时' : '每' + value + '分钟' }))
const retentionOptions = [
  { value: 'week', label: '保留最近 7 天' },
  { value: 'count', label: '按份数保留' },
] satisfies { value: BackupSettings['retention']; label: string }[]
const weekHint = computed(() => {
  const plan = draft.value
  if (plan?.retention !== 'week') return undefined
  const estimate = plan.enabled ? `按当前间隔，7 天约有 ${7 * 1440 / plan.interval} 份自动备份。` : ''
  return estimate + '手动备份也保留 7 天。下次备份成功后清理超过 7 天的新格式恢复点。'
})
const schedule = computed(() => intervals.find(i => i.value === state.value?.settings.interval)?.label)
const date = (v?: number) => v ? new Date(v * 1000).toLocaleString('zh-CN', {hour12:false}) : '暂无记录'
const size = (v?: number) => !v ? '—' : v < 1048576 ? (v/1024).toFixed(1) + ' KiB' : (v/1048576).toFixed(1) + ' MiB'
const asTime = (p: BackupPoint) => date(Number(p.id.split('-')[0]))
const running = computed(() => state.value?.job?.action === 'verify' ? '校验中…' : '备份中…')
let timer: ReturnType<typeof setTimeout>
let sequence = 0
let stopped = false
async function refresh() {
  const id = ++sequence
  clearTimeout(timer)
  try {
    const result = await academyApi.backups()
    if (id !== sequence) return
    if (state.value?.job && !result.job && !result.error) feedback.value = state.value.job.action === 'verify' ? '校验通过。' : '本机备份完成，请核对异机复制结果。'
    state.value = result
    page.value = Math.min(page.value, Math.max(1, Math.ceil(result.history.length / 6)))
    if (!draft.value && !confirming.value) error.value = ''
  } catch (e) {
    if (id === sequence) error.value = e instanceof Error ? e.message : '读取备份状态失败。'
  } finally {
    if (!stopped && id === sequence) timer = setTimeout(refresh, state.value?.job ? 3000 : 30000)
  }
}
async function submit(action: 'backup' | 'settings' | 'verify' | 'confirm', point?: BackupPoint) {
  if (busy.value) return
  clearTimeout(timer)
  ++sequence
  busy.value = true
  error.value = feedback.value = ''
  try {
    await academyApi.backupAction(action, action === 'settings' ? draft.value : {point: point?.id})
    draft.value = confirming.value = undefined
    if (action === 'settings') feedback.value = '自动备份设置已保存。'
    if (action === 'confirm') feedback.value = '已记录管理员的异机核对结果。'
    if (action === 'backup') page.value = 1
    await refresh()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '操作失败，请重试。'
    if (!stopped) timer = setTimeout(refresh, 15000)
  } finally { busy.value = false }
}
function close() {
  draft.value = confirming.value = undefined
  error.value = ''
}
onMounted(refresh)
onBeforeUnmount(() => { stopped = true; ++sequence; clearTimeout(timer) })
</script>
<template>
  <UiBanner v-if="error && !draft && !confirming" tone="danger">{{ error }}</UiBanner>
  <UiBanner v-if="!state && !error">正在读取备份状态…</UiBanner>
  <template v-if="state">
    <UiBanner v-if="state.hold" tone="warn">恢复验收中，通知和 Windows 人员同步已暂停。确认旧站已隔离后，在服务器运行 09-resume.bat。</UiBanner>
    <UiBanner v-if="!state.workerOnline" tone="danger">备份服务未连接，请检查后台服务与数据目录权限。</UiBanner>
    <UiBanner v-if="state.error" tone="danger">{{ date(state.error.at) }} · {{ state.error.message }}</UiBanner>
    <UiBanner v-else-if="state.overdue" tone="warn">最近成功的备份已超过两个计划周期。</UiBanner>
    <UiBanner v-else-if="feedback">{{ feedback }}</UiBanner>
    <section class="panel pad platform-section dr-panel">
      <div class="dr-row">
        <h2>备份概况</h2>
        <div class="actions">
          <UiButton :disabled="busy" @click="draft = { ...state.settings }">备份设置</UiButton>
          <UiButton primary :disabled="busy || !!state.job || !state.workerOnline" @click="submit('backup')">{{ state.job ? running : '立即备份' }}</UiButton>
        </div>
      </div>
      <div class="dr-grid">
        <div><span class="muted">最近本机备份</span><strong>{{ date(state.lastBackup) }}</strong>
          <small>共 {{ state.history.length }} 份 · 新格式保留{{ state.settings.retention === 'week' ? '最近 7 天' : ` ${state.settings.keep} 份` }}</small></div>
        <div><span class="muted">自动备份</span><strong>{{ state.settings.enabled ? schedule : '已关闭' }}</strong>
          <small>钉钉异常提醒{{ state.settings.alert ? '已开启' : '未开启' }}</small></div>
        <div><span class="muted">异机副本 · 人工核对</span><strong>{{ state.offsite ? date(Number(state.offsite.point.split('-')[0])) : '尚未确认' }}</strong>
          <small>{{ state.offsite ? state.offsite.by + ' 于 ' + date(state.offsite.at) + ' 核对' : '请在备份软件中核对后记录' }}</small></div>
      </div>
      <p class="muted">新备份未加密，包含业务数据和对接凭据。请限制本机和异机备份目录的访问权限。</p>
    </section>
    <div class="dr-layout">
      <section class="panel pad platform-section dr-panel">
        <div class="dr-row"><h2>本机恢复点</h2><UiButton :disabled="busy" @click="refresh">刷新</UiButton></div>
        <p class="muted">大小不含课件。校验会读取本机课件，历史课件已被删除时请用异机副本校验。</p>
        <p v-if="!visible.length">暂无恢复点。首次备份完成后会在这里显示。</p>
        <div v-for="p in visible" :key="p.id" class="dr-row dr-file">
          <div><strong>{{ asTime(p) }}</strong> <span class="muted">{{ p.version }}</span><small>{{ p.id }}<template v-if="p.encrypted !== undefined"> · {{ p.encrypted ? '旧版加密' : '未加密' }}</template></small></div>
          <div v-if="p.keyRequired">请核对旧版恢复密钥和清单</div>
          <div v-else-if="p.invalid">文件异常，请检查备份目录</div>
          <div v-else>{{ size(p.size) }} · {{ p.files }} 个配套文件<small>{{ state.verified?.point === p.id ? '校验通过 · ' + date(state.verified.at) : '未记录最近校验' }}</small></div>
          <div class="actions">
            <UiButton :disabled="busy || !!state.job || !state.workerOnline" @click="submit('verify', p)">校验</UiButton>
            <UiButton :disabled="busy || p.invalid" @click="confirming = p">{{ state.offsite?.point === p.id ? '已核对异机副本' : '核对异机副本' }}</UiButton>
          </div>
        </div>
        <UiPagination :page="page" :page-size="6" :total="state.history.length" @change="page=$event"/>
      </section>
      <div class="panel pad dr-panel dr-guide">
        <h2>换机恢复准备</h2>
        <p>一起备份 <code>backup</code>、<code>data/media</code> 和 <code>data/rendered</code>。在原站用 <code>07-verify-backup.bat</code> 校验副本，在新机解压同版本完整包，运行 <code>08-restore.bat</code>，无需恢复密钥。</p>
        <p v-if="hasLegacy">旧版加密备份仍需原 <code>recovery.key</code> 和 v0.5.22 完整包，不参与自动清理。</p>
      </div>
    </div>
    <UiDialog v-if="draft" title="备份设置" :busy="busy" @close="close">
      <form class="platform-form" @submit.prevent="submit('settings')">
        <UiCheck v-model="draft.enabled" label="开启自动备份"/>
        <UiField label="备份间隔"><UiSelect v-model="draft.interval" aria-label="备份间隔" :disabled="!draft.enabled" :options="intervals"/></UiField>
        <UiField label="本地保留策略" :hint="weekHint">
          <UiSelect v-model="draft.retention" aria-label="本地保留策略" :options="retentionOptions"/>
        </UiField>
        <UiField v-if="draft.retention === 'count'" label="本地保留份数" hint="2 至 365 份。下次备份成功后只清理超出数量的新格式恢复点，请先确认异机副本。">
          <input v-model.number="draft.keep" required type="number" min="2" max="365"/>
        </UiField>
        <UiCheck v-model="draft.alert" label="备份或校验失败时，通过钉钉通知我"/>
        <small class="muted">需要为当前超级管理员配置钉钉工作通知。服务器离线告警请在独立备份软件中设置。</small>
        <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
        <UiDialogFooter label="保存设置" :busy="busy" @cancel="close"/>
      </form>
    </UiDialog>
    <UiDialog v-if="confirming" title="核对异机副本" :busy="busy" @close="close">
      <form class="platform-form" @submit.prevent="submit('confirm', confirming)">
        <p>请先在备份软件确认恢复点 {{ confirming.id }} 的清单、数据库、配置、对接凭据及课件已复制到独立设备。</p>
        <UiBanner tone="warn">此操作仅记录人工核对结果，不执行复制或自动检测 NAS。</UiBanner>
        <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
        <UiDialogFooter label="已核对，记录结果" :busy="busy" @cancel="close"/>
      </form>
    </UiDialog>
  </template>
</template>
<style scoped>
.dr-panel { display: grid; gap: 16px; overflow-wrap: anywhere; }
.dr-panel h2, .dr-panel p { margin: 0; }
.dr-row { display: flex; gap: 12px; align-items: center; justify-content: space-between; flex-wrap: wrap; }
.dr-row .actions { display: flex; gap: 8px; flex-wrap: wrap; }
.dr-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 16px; }
.dr-grid strong { display: block; margin: 6px 0; font-size: 16px; }
.dr-panel small { display: block; color: var(--muted); margin-top: 4px; }
.dr-file { padding-top: 16px; border-top: 1px solid var(--line); }
.dr-guide p { line-height: 1.65; color: var(--muted); }
.dr-guide code { color: var(--ink); }
.dr-layout { display: grid; align-items: start; gap: 16px; margin-top: 16px; }
.dr-layout > .dr-panel { min-width: 0; margin: 0; max-width: none; }
.dr-file { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; }
@media (min-width: 1200px) {
  .dr-layout { grid-template-columns: minmax(0, 1fr) minmax(260px, 27%); }
}
@media (max-width: 950px), (min-width: 1200px) and (max-width: 1260px) {
  .dr-file { grid-template-columns: minmax(0, 1fr) auto; }
  .dr-file .actions { grid-column: 1 / -1; }
}
@media (max-width: 520px) {
  .dr-file { grid-template-columns: minmax(0, 1fr); gap: 8px; }
}
</style>
