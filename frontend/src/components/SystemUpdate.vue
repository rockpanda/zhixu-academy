<script setup lang="ts">
import { ref } from 'vue'
import { academyApi, type UpdateInfo } from '../api/client'
import UiBanner from './UiBanner.vue'
import UiButton from './UiButton.vue'

defineProps<{ current: string }>()
const busy = ref(false)
const error = ref('')
const result = ref<UpdateInfo>()
const kinds = ['incremental', 'offline'] as const

async function check() {
  if (busy.value) return
  busy.value = true
  result.value = undefined
  error.value = ''
  try {
    result.value = await academyApi.checkUpdate()
  } catch (reason) {
    error.value = reason instanceof Error && reason.name !== 'TimeoutError'
      ? reason.message : '检查超时，请稍后重试。'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="panel pad platform-section update-panel" aria-label="系统更新">
    <div class="update-row">
      <div>
        <div class="muted">当前版本</div>
        <h2>{{ current }}</h2>
      </div>
      <UiButton primary :disabled="busy" @click="check">{{ busy ? '正在检查…' : '检查更新' }}</UiButton>
    </div>
    <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
    <template v-if="result">
      <div class="update-row" role="status">
        <strong>{{ result.available ? '发现新版本' : '无需升级，最新正式版为' }} {{ result.latest }}</strong>
        <a :href="result.url" target="_blank" rel="noopener noreferrer">查看发布说明 ↗</a>
      </div>
      <template v-if="result.available">
        <template v-for="kind in kinds" :key="kind">
          <div v-if="result.packages[kind]" class="update-row update-file">
            <div>
              <strong>{{ kind === 'offline' ? 'Windows 完整包' : 'Windows 增量包' }}</strong>
              <span v-if="result.recommended === kind" class="chip success">推荐</span>
              <div class="muted">{{ (result.packages[kind].size / 1048576).toFixed(1) }} MiB</div>
            </div>
            <div class="update-links">
              <a :href="result.packages[kind].checksum.url">SHA-256</a>
              <a class="btn" :href="result.packages[kind].url">下载{{ kind === 'offline' ? '完整包' : '增量包' }}</a>
            </div>
          </div>
        </template>
      </template>
    </template>
    <div class="update-help">
      <strong>如何在线升级</strong>
      <p>Windows 离线包部署请在服务器的运行目录双击 <code>05-online-update.bat</code>，按提示下载并校验。增量包不兼容时可改选完整包。</p>
      <p>Git 部署请在服务器运行 <code>升级容器.command</code>。</p>
      <p class="muted">检查更新只读取 GitHub 正式版信息。升级会短暂停服，请先独立备份，在维护窗口确认安装。</p>
    </div>
  </section>
</template>

<style scoped>
.update-panel { display: grid; gap: 20px; }
.update-row, .update-links { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
.update-row { justify-content: space-between; }
.update-row h2 { margin: 4px 0 0; }
.update-file, .update-help { border-top: 1px solid var(--line); padding-top: 16px; }
.update-file .chip { margin-left: 8px; }
.update-help p { margin: 8px 0 0; line-height: 1.65; overflow-wrap: anywhere; }
.update-panel a:not(.btn) { color: var(--accent-text); }
@media (max-width: 520px) {
  .update-file { flex-direction: column; align-items: stretch; }
  .update-links { justify-content: space-between; }
}
</style>
