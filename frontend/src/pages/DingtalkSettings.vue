<script setup lang="ts">
import { computed, reactive, ref, watch, onMounted } from 'vue'
import { academyApi } from '../api/client'
import type { DingNotices, DingtalkDeptMapItem, DingtalkRemoteDept } from '../api/types'
import { useSessionStore } from '../stores/session'
import PageHeader from '../components/PageHeader.vue'
import UiDataTable from '../components/UiDataTable.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCheck from '../components/UiCheck.vue'
import UiField from '../components/UiField.vue'
import UiSelect from '../components/UiSelect.vue'

const notices = ref<DingNotices>()
const loadingNotices = ref(false)
const noticeError = ref('')
const deliveries = computed(() => (notices.value?.rows || []).map((row, key) => ({
  key, cells: [row.title, row.kind, row.person, row.state, new Date(row.created * 1000).toLocaleString('zh-CN')]
})))
let noticeRequest = 0
async function refreshNotices() {
  const request = ++noticeRequest
  loadingNotices.value = true
  noticeError.value = ''
  try {
    const data = await academyApi.dingNotices()
    if (request === noticeRequest) notices.value = data
  } catch (e) {
    if (request === noticeRequest) noticeError.value = (e as Error).message
  } finally {
    if (request === noticeRequest) loadingNotices.value = false
  }
}
onMounted(refreshNotices)

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const status = computed(() => snapshot.value?.state.dingtalkStatus || {})
const deptMap = computed(() => snapshot.value?.state.dingtalkDeptMap || [])
const depts = computed(() => snapshot.value?.depts || [])

const configForm = reactive({
  enabled: false,
  appKey: '',
  appSecret: '',
  corpId: '',
})

const remoteDepts = ref<DingtalkRemoteDept[] | null>(null)
const remoteMapping = ref<Record<string, string>>({})
const showManual = ref(false)
const manualRows = ref<{ ding_dept_id: string; dept_name: string }[]>([])

const busy = ref(false)
const message = reactive({ config: '', callback: '', departments: '' })
const issue = reactive({ config: '', callback: '', departments: '' })
const receiptTone: Record<string, string> = {
  已读: 'success', 未读: 'amber', 失败: 'red', 结果未知: 'amber',
}
const callbackInputRef = ref<HTMLInputElement | null>(null)

watch(
  [() => status.value.enabled, () => status.value.appKey, () => status.value.corpId],
  () => {
    const value = status.value
    configForm.enabled = Boolean(value.enabled)
    configForm.appKey = value.appKey || ''
    configForm.corpId = value.corpId || ''
  },
  { immediate: true },
)

watch(
  () => JSON.stringify(deptMap.value),
  () => {
    const list = deptMap.value
    manualRows.value = list.map(item => ({ ding_dept_id: item.ding_dept_id, dept_name: item.dept_name }))
  },
  { immediate: true },
)

const secretHint = computed(() => (status.value.hasSecret ? '已保存，不修改请留空' : '从钉钉应用里复制'))

async function saveConfig() {
  if (busy.value) return
  busy.value = true
  issue.config = ''
  message.config = ''
  try {
    await academyApi.saveDingtalkConfig({
      enabled: configForm.enabled,
      appKey: configForm.appKey,
      appSecret: configForm.appSecret,
      corpId: configForm.corpId,
    })
    configForm.appSecret = ''
    await Promise.all([session.load(), refreshNotices()])
    message.config = '已保存。接下来把地址贴到钉钉。'
  } catch (reason) {
    issue.config = reason instanceof Error ? reason.message : '保存失败，请重试。'
  } finally {
    busy.value = false
  }
}

async function copyCallback() {
  const value = status.value.redirectUri || ''
  if (!value) return
  try {
    await navigator.clipboard.writeText(value)
  } catch {
    callbackInputRef.value?.focus()
    callbackInputRef.value?.select()
    document.execCommand('copy')
  }
  issue.callback = ''
  message.callback = '地址已复制'
}

async function testConnection() {
  if (busy.value) return
  busy.value = true
  issue.callback = ''
  message.callback = ''
  try {
    const result = await academyApi.testDingtalk()
    message.callback = result.message || '已连上钉钉'
  } catch (reason) {
    issue.callback = reason instanceof Error ? reason.message : '连接检查失败。'
  } finally {
    busy.value = false
  }
}

async function fetchRemoteDepts() {
  if (busy.value) return
  busy.value = true
  issue.departments = ''
  message.departments = ''
  try {
    const result = await academyApi.dingtalkDepartments()
    const list = result.departments || []
    remoteDepts.value = list
    const saved = new Map(deptMap.value.map(item => [String(item.ding_dept_id), item.dept_name]))
    const nextMap: Record<string, string> = {}
    for (const item of list) {
      nextMap[String(item.id)] = saved.get(String(item.id)) || (depts.value.includes(item.name) ? item.name : '')
    }
    remoteMapping.value = nextMap
    message.departments = list.length ? `已读取 ${list.length} 个部门` : ''
  } catch (reason) {
    issue.departments = reason instanceof Error ? reason.message : '读取钉钉部门失败。'
  } finally {
    busy.value = false
  }
}

function toggleManual() {
  showManual.value = !showManual.value
  if (showManual.value && !manualRows.value.length) addManualRow()
}

function addManualRow() {
  manualRows.value.push({ ding_dept_id: '', dept_name: depts.value[0] || '' })
}

async function saveDeptMapping() {
  if (busy.value) return
  busy.value = true
  issue.departments = ''
  message.departments = ''
  try {
    const seen = new Set<string>()
    const items: DingtalkDeptMapItem[] = []
    if (remoteDepts.value) {
      for (const item of remoteDepts.value) {
        const dingId = String(item.id)
        const deptName = remoteMapping.value[dingId] || ''
        if (!dingId || !deptName || seen.has(dingId)) continue
        seen.add(dingId)
        items.push({ ding_dept_id: dingId, dept_name: deptName })
      }
    }
    if (showManual.value) {
      for (const row of manualRows.value) {
        const dingId = row.ding_dept_id.trim()
        const deptName = row.dept_name
        if (!dingId || !deptName || seen.has(dingId)) continue
        seen.add(dingId)
        items.push({ ding_dept_id: dingId, dept_name: deptName })
      }
    }
    await academyApi.saveDingtalkDeptMap(items)
    await session.load()
    message.departments = '部门对应已保存'
  } catch (reason) {
    issue.departments = reason instanceof Error ? reason.message : '保存对应失败。'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <template v-if="snapshot">
    <PageHeader title="钉钉设置" description="配置员工扫码登录和部门对应关系，查看学习任务通知。" />

    <section class="panel pad platform-section ding-section">
      <div class="sec-title"><h2><span class="count">1</span>配置钉钉应用</h2></div>
      <form class="platform-form" @submit.prevent="saveConfig">
        <UiCheck v-model="configForm.enabled" label="允许用钉钉登录" />
        <div class="integration-keys">
          <UiField label="应用 Key" hint="打开钉钉应用，复制 AppKey。">
            <input v-model="configForm.appKey" maxlength="128" autocomplete="off" />
          </UiField>
          <UiField label="应用密钥" hint="复制 AppSecret。保存后不再显示。">
            <input
              v-model="configForm.appSecret"
              type="password"
              maxlength="256"
              autocomplete="new-password"
              :placeholder="secretHint"
            />
          </UiField>
          <UiField label="企业 ID" hint="填写 CorpId，限制为本企业员工登录。">
            <input v-model="configForm.corpId" maxlength="128" autocomplete="off" placeholder="选填" />
          </UiField>
        </div>
        <p v-if="status.enabled && status.hasSecret && !status.mock" class="footnote">已在登录页启用钉钉登录。</p>
        <p v-if="status.mock" class="footnote">当前是演示，不会连接真正的钉钉。</p>
        <div class="actions">
          <a class="btn" href="https://open-dev.dingtalk.com/" target="_blank" rel="noopener noreferrer">打开钉钉开放平台</a>
          <UiButton primary type="submit" :disabled="busy">{{ busy ? '正在提交…' : '保存配置' }}</UiButton>
        </div>
        <UiBanner v-if="issue.config" tone="danger">{{ issue.config }}</UiBanner>
        <UiBanner v-else-if="message.config">{{ message.config }}</UiBanner>
      </form>
    </section>

    <section class="panel pad platform-section ding-section">
      <div class="sec-title"><h2><span class="count">2</span>设置回调地址</h2></div>
      <div v-if="status.redirectUri" class="dingtalk-copy">
        <label class="field">
          回调地址
          <input ref="callbackInputRef" id="dingtalk-callback" readonly :value="status.redirectUri" />
        </label>
        <UiButton @click="copyCallback">复制地址</UiButton>
      </div>
      <p v-else class="footnote">请用员工实际打开的网址进入本页，地址会显示在这里。</p>
      <div class="ding-guide">
        <p class="footnote">在钉钉开放平台保存应用的回调地址，开通通讯录读取权限后测试连接。</p>
        <UiButton :disabled="busy" @click="testConnection">测试连接</UiButton>
      </div>
      <UiBanner v-if="issue.callback" tone="danger">{{ issue.callback }}</UiBanner>
      <UiBanner v-else-if="message.callback">{{ message.callback }}</UiBanner>
    </section>

    <section class="panel pad platform-section ding-section">
      <div class="sec-title"><h2><span class="count">3</span>关联部门</h2></div>
      <p class="footnote">选择每个钉钉部门对应的学堂部门。员工所属部门未关联时，无法通过钉钉登录。</p>

      <template v-if="depts.length">
        <div class="actions">
          <UiButton :primary="!remoteDepts?.length && !showManual" :disabled="busy" @click="fetchRemoteDepts">读取钉钉部门</UiButton>
          <UiButton :aria-expanded="showManual" @click="toggleManual">{{ showManual ? '收起手动填写' : '手动填写编号' }}</UiButton>
        </div>

        <UiBanner v-if="issue.departments" tone="danger">{{ issue.departments }}</UiBanner>
        <UiBanner v-else-if="message.departments">{{ message.departments }}</UiBanner>
        <template v-if="remoteDepts">
          <div v-if="remoteDepts.length" class="ding-mappings">
            <div class="dingtalk-dept-head">
              <span>钉钉里的部门</span>
              <span>本平台的部门</span>
            </div>
            <div v-for="item in remoteDepts" :key="item.id" class="dingtalk-dept-row">
              <span>{{ item.name }}</span>
              <UiSelect
                v-model="remoteMapping[String(item.id)]"
                :aria-label="`${item.name} 对应的部门`"
                :options="[
                  { value: '', label: '先不对应' },
                  ...depts.map(dept => ({ value: dept, label: dept })),
                ]"
              />
            </div>
          </div>
          <p v-else class="footnote">没有读到部门。</p>
        </template>
        <ul v-else-if="deptMap.length && !showManual" class="dingtalk-current">
          <li v-for="item in deptMap" :key="item.ding_dept_id">
            {{ item.dept_name }}<span>钉钉部门 {{ item.ding_dept_id }}</span>
          </li>
        </ul>

        <div v-if="showManual" id="dingtalk-manual" class="ui-surface">
          <div id="dingtalk-map-list">
            <div v-for="(row, index) in manualRows" :key="index" class="dingtalk-map-row">
              <UiField label="钉钉部门编号">
                <input v-model="row.ding_dept_id" maxlength="64" />
              </UiField>
              <UiField label="学堂部门">
                <UiSelect
                  v-model="row.dept_name"
                  aria-label="对应部门"
                  :options="depts.map(dept => ({ value: dept, label: dept }))"
                />
              </UiField>
              <button type="button" class="linkbtn" @click="manualRows.splice(index, 1)">移除</button>
            </div>
          </div>
        </div>
        <div v-if="showManual || remoteDepts?.length" class="actions ding-save">
          <UiButton v-if="showManual" icon="plus" @click="addManualRow">添加一行</UiButton>
          <UiButton primary icon="save" :disabled="busy" @click="saveDeptMapping">保存对应</UiButton>
        </div>
      </template>

      <template v-else>
        <p class="footnote">先把本平台的部门建好，再回来选择。</p>
        <div class="actions">
          <RouterLink class="btn" :to="{ name: 'departments' }">去部门管理</RouterLink>
        </div>
      </template>
    </section>
    <section class="panel pad platform-section ding-section">
      <div class="sec-title"><h2>工作通知<span v-if="notices" class="chip" :class="notices.ready ? 'success' : 'neutral'">{{ notices.ready ? '已开启' : notices.enabled ? '待配置' : '未开启' }}</span></h2><UiButton :disabled="loadingNotices" @click="refreshNotices">刷新记录</UiButton></div>
      <UiBanner v-if="noticeError" tone="danger">{{ noticeError }}</UiBanner>
      <template v-else-if="notices">
        <p v-if="!notices.enabled" class="footnote">请在服务器配置接收人并开启工作通知，即可发送任务指派、催办和到期提醒。</p>
        <UiBanner v-else-if="!notices.ready" tone="warn">请核对应用密钥、企业 ID 和通知配置，并启用钉钉应用。</UiBanner>
        <p v-else class="footnote">已配置 {{ notices.count }} 人。下方显示最近 20 条记录，已受理表示钉钉已接收请求。</p>
        <UiDataTable v-if="deliveries.length" :headers="['任务','类型','学堂账号','回执','创建时间']" :rows="deliveries">
          <template #cell="{ column, value }">
            <span v-if="column === 3" class="chip" :class="receiptTone[value] || 'neutral'">{{ value }}</span>
            <template v-else>{{ value }}</template>
          </template>
        </UiDataTable>
        <p v-else-if="notices.ready" class="footnote">暂无工作通知记录。</p>
      </template>
    </section>
  </template>
</template>
