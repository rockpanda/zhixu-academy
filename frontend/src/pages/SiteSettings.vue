<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { academyApi } from '../api/client'
import { useSessionStore } from '../stores/session'
import BackupCenter from '../components/BackupCenter.vue'
import SystemUpdate from '../components/SystemUpdate.vue'
import PageHeader from '../components/PageHeader.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCheck from '../components/UiCheck.vue'
import UiDialog from '../components/UiDialog.vue'
import UiField from '../components/UiField.vue'
import UiSelect from '../components/UiSelect.vue'

const route = useRoute()
const session = useSessionStore()
const snapshot = computed(() => session.snapshot)

const rules = computed(() => snapshot.value?.state.siteSettings)
const loginCopy = computed(() => snapshot.value?.state.loginCopy)
const siteVersion = computed(() => snapshot.value?.state.siteVersion)
const activeTab = computed<'rules' | 'login' | 'update' | 'backup'>(() => {
  if (route.params.section === 'backup' && siteVersion.value) return 'backup'
  if (route.params.section === 'update' && siteVersion.value) return 'update'
  if ((route.name === 'login-copy' || route.params.section === 'login') && loginCopy.value) return 'login'
  return rules.value ? 'rules' : 'login'
})

const busy = ref(false)
const error = ref('')
const feedback = ref('')
const previewModal = ref<{ title: string; src: string } | null>(null)

const rulesForm = reactive({
  revision: 1,
  threshold: 90,
  dwell: 2,
  reminderDays: '3,1',
  courseTrashRetentionDays: 0,
})

const loginForm = reactive({
  revision: 1,
  siteTitle: '',
  formTitle: '',
  message: '',
  resetLogo: false,
  resetPanel: false,
  resetBackdrop: false,
})

const assetFiles = reactive<{ logo: File | null; panel: File | null; backdrop: File | null }>({
  logo: null,
  panel: null,
  backdrop: null,
})

watch(
  () => rules.value?.revision,
  () => {
    const value = rules.value
    if (!value) return
    rulesForm.revision = value.revision || 1
    rulesForm.threshold = value.threshold ?? 90
    rulesForm.dwell = value.dwell ?? 2
    rulesForm.reminderDays = (value.reminderDays || [3, 1]).join(',')
    rulesForm.courseTrashRetentionDays = value.courseTrashRetentionDays || 0
  },
  { immediate: true },
)

watch(
  () => loginCopy.value?.revision,
  () => {
    const value = loginCopy.value
    if (!value) return
    loginForm.revision = value.revision || 1
    loginForm.siteTitle = value.siteTitle || ''
    loginForm.formTitle = value.formTitle || ''
    loginForm.message = value.message || ''
    loginForm.resetLogo = false
    loginForm.resetPanel = false
    loginForm.resetBackdrop = false
    assetFiles.logo = null
    assetFiles.panel = null
    assetFiles.backdrop = null
  },
  { immediate: true },
)

watch(activeTab, () => {
  error.value = ''
  feedback.value = ''
})

function readFileBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1])
    reader.onerror = () => reject(new Error('无法读取图片，请重新选择。'))
    reader.readAsDataURL(file)
  })
}

async function submitRules() {
  if (busy.value) return
  error.value = ''
  feedback.value = ''
  const parsedDays = rulesForm.reminderDays
    .split(',')
    .map(part => part.trim())
    .filter(Boolean)
    .map(Number)
  if (!parsedDays.length || parsedDays.some(value => !Number.isInteger(value) || value < 0 || value > 30)) {
    error.value = '催办提前提醒天数需为 0–30 的整数，多个用英文逗号分隔。'
    return
  }
  busy.value = true
  try {
    await academyApi.saveSiteSettings({
      revision: rulesForm.revision,
      threshold: Number(rulesForm.threshold),
      dwell: Number(rulesForm.dwell),
      reminderDays: parsedDays,
      courseTrashRetentionDays: Number(rulesForm.courseTrashRetentionDays),
    })
    await session.load()
    feedback.value = '学习规则已保存'
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '保存失败，请重试。'
  } finally {
    busy.value = false
  }
}

async function submitLoginCopy() {
  if (busy.value) return
  error.value = ''
  feedback.value = ''
  busy.value = true
  try {
    const payload: Record<string, unknown> = {
      revision: loginForm.revision,
      siteTitle: loginForm.siteTitle,
      formTitle: loginForm.formTitle,
      message: loginForm.message,
    }
    const assets: { key: 'logo' | 'panel' | 'backdrop'; label: string; reset: boolean }[] = [
      { key: 'logo', label: 'Logo', reset: loginForm.resetLogo },
      { key: 'panel', label: '左侧图片', reset: loginForm.resetPanel },
      { key: 'backdrop', label: '背景图片', reset: loginForm.resetBackdrop },
    ]
    for (const item of assets) {
      const file = assetFiles[item.key]
      if (file) {
        if (item.reset) throw new Error(`请选择上传新${item.label}或恢复默认。`)
        if (!file.size || file.size > 1024 * 1024) throw new Error(`${item.label}请选择不超过 1 MB 的图片。`)
        const ext = file.name.split('.').pop()?.toLowerCase() || ''
        const mimeMap: Record<string, string> = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp' }
        payload[`${item.key}Mime`] = mimeMap[ext] || file.type
        payload[`${item.key}Action`] = 'upload'
        payload[`${item.key}Data`] = await readFileBase64(file)
      } else if (item.reset) {
        payload[`${item.key}Action`] = 'reset'
      }
    }
    await academyApi.saveLoginCopy(payload)
    await session.load()
    feedback.value = '登录页已保存'
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '保存失败，请重试。'
  } finally {
    busy.value = false
  }
}

const sceneCards = computed(() => {
  const copy = loginCopy.value
  if (!copy || copy.hasLogo === undefined) return []
  const rev = copy.revision || 1
  return [
    {
      key: 'logo' as const,
      title: '登录页 Logo',
      note: '显示在登录卡片和登录后的左上角。',
      custom: Boolean(copy.hasLogo),
      src: copy.hasLogo ? `/login-logo?v=${rev}` : '',
    },
    {
      key: 'panel' as const,
      title: '左侧图片',
      note: '登录卡片左侧的大图。',
      custom: Boolean(copy.hasPanel),
      src: `/login-panel.jpg?v=${rev}`,
    },
    {
      key: 'backdrop' as const,
      title: '背景图片',
      note: '登录页整页背景。',
      custom: Boolean(copy.hasBackdrop),
      src: `/login-bg.jpg?v=${rev}`,
    },
  ]
})

function onPickAsset(key: 'logo' | 'panel' | 'backdrop', event: Event) {
  const input = event.target as HTMLInputElement
  assetFiles[key] = input.files?.[0] || null
}
</script>

<template>
  <template v-if="snapshot">
    <PageHeader
      title="全站设置"
      :description="activeTab === 'backup' ? '查看本机恢复点，核对异机副本与恢复准备情况。' : activeTab === 'update' ? '检查官方发布版本，选择适合当前站点的升级方式。' : activeTab === 'login' ? '配置登录页标题、欢迎语与展示图片。' : '配置全站通用的视频、课件、任务催办与回收站规则。'"
    />

    <nav v-if="rules && loginCopy" class="tabbar platform-tabs" aria-label="全站设置">
      <RouterLink
        class="tab"
        :class="{ sel: activeTab === 'rules' }"
        :to="{ name: 'site-settings' }"
        :aria-current="activeTab === 'rules' ? 'page' : undefined"
      >
        学习规则
      </RouterLink>
      <RouterLink
        class="tab"
        :class="{ sel: activeTab === 'login' }"
        :to="{ name: 'site-settings', params: { section: 'login' } }"
        :aria-current="activeTab === 'login' ? 'page' : undefined"
      >
        登录页
      </RouterLink>
      <RouterLink
        v-if="siteVersion"
        class="tab"
        :class="{ sel: activeTab === 'update' }"
        :to="{ name: 'site-settings', params: { section: 'update' } }"
        :aria-current="activeTab === 'update' ? 'page' : undefined"
      >
        系统更新
      </RouterLink>
      <RouterLink
        v-if="siteVersion" class="tab" :class="{ sel: activeTab === 'backup' }"
        :to="{ name: 'site-settings', params: { section: 'backup' } }"
        :aria-current="activeTab === 'backup' ? 'page' : undefined"
      >备份与恢复</RouterLink>
    </nav>

    <UiBanner v-if="feedback">{{ feedback }}</UiBanner>
    <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>

    <BackupCenter v-if="activeTab === 'backup' && siteVersion" />
    <SystemUpdate v-else-if="activeTab === 'update' && siteVersion" :current="siteVersion" />
    <section v-else-if="activeTab === 'rules' && rules" class="panel pad platform-section">
      <div class="sec-title"><h2>学习规则</h2></div>
      <form class="platform-form" @submit.prevent="submitRules">
        <div class="formgrid">
          <UiField label="视频完成阈值（%）">
            <input v-model.number="rulesForm.threshold" type="number" min="50" max="100" required />
          </UiField>
          <UiField label="课件每页停留（秒）">
            <input v-model.number="rulesForm.dwell" type="number" min="1" max="120" required />
          </UiField>
        </div>
        <div class="formgrid">
          <UiField label="任务催办提前天数（逗号分隔）">
            <input v-model="rulesForm.reminderDays" placeholder="3,1" required />
          </UiField>
          <UiField label="课程回收站保留天数">
            <UiSelect
              v-model="rulesForm.courseTrashRetentionDays"
              aria-label="课程回收站保留天数"
              :options="[0, 7, 30, 90].map(day => ({ value: day, label: day ? `${day} 天` : '关闭自动清理' }))"
            />
          </UiField>
        </div>
        <div class="actions account-form-actions">
          <UiButton primary type="submit" :disabled="busy">{{ busy ? '正在提交…' : '保存学习规则' }}</UiButton>
        </div>
      </form>
    </section>

    <section v-else-if="activeTab === 'login' && loginCopy" class="panel pad platform-section">
      <div class="sec-title"><h2>登录页</h2></div>
      <form id="login-copy-form" @submit.prevent="submitLoginCopy">
        <div class="formgrid">
          <UiField label="平台标题">
            <input v-model="loginForm.siteTitle" maxlength="32" required />
          </UiField>
          <UiField label="登录标题（选填）">
            <input v-model="loginForm.formTitle" maxlength="40" placeholder="留空则不显示登录标题" />
          </UiField>
        </div>
        <UiField label="登录提示或寄语">
          <input v-model="loginForm.message" maxlength="160" required />
        </UiField>

        <div v-if="sceneCards.length" class="login-asset-grid">
          <section v-for="card in sceneCards" :key="card.key" class="login-asset-card">
            <button
              v-if="card.src"
              type="button"
              class="login-scene-frame"
              :aria-label="`预览${card.title}`"
              @click="previewModal = { title: card.title, src: card.src }"
            >
              <img :src="card.src" alt="" />
            </button>
            <div v-else class="login-scene-frame">
              <span class="login-scene-empty">默认标识</span>
            </div>
            <div>
              <h3>{{ card.title }}</h3>
              <p class="footnote">
                {{ card.note }}支持 PNG、JPG、WebP，最大 1 MB。{{ card.src ? '点击图片可以看全图。' : '' }}
              </p>
              <label class="btn">
                {{ assetFiles[card.key] ? assetFiles[card.key]!.name : '选择图片' }}
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
                  hidden
                  @change="onPickAsset(card.key, $event)"
                />
              </label>
              <UiCheck
                v-if="card.custom"
                :model-value="card.key === 'logo' ? loginForm.resetLogo : card.key === 'panel' ? loginForm.resetPanel : loginForm.resetBackdrop"
                label="恢复默认"
                @update:model-value="card.key === 'logo' ? (loginForm.resetLogo = $event) : card.key === 'panel' ? (loginForm.resetPanel = $event) : (loginForm.resetBackdrop = $event)"
              />
            </div>
          </section>
        </div>

        <div class="actions account-form-actions">
          <a class="btn" href="/login" target="_blank" rel="noopener">查看登录页</a>
          <UiButton primary type="submit" :disabled="busy">{{ busy ? '正在提交…' : '保存设置' }}</UiButton>
        </div>
      </form>
    </section>

    <UiDialog v-if="previewModal" :title="previewModal.title" @close="previewModal = null">
      <img class="login-scene-full" :src="previewModal.src" alt="" />
    </UiDialog>
  </template>
</template>
