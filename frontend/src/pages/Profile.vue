<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { academyApi } from '../api/client'
import type { WechatStatus } from '../api/types'
import { shownRoles } from '../domain/reports'
import { flushStudyBeforeLogout } from '../domain/study'
import { useSessionStore } from '../stores/session'
import PageHeader from '../components/PageHeader.vue'
import UiButton from '../components/UiButton.vue'
import UiIcon from '../components/UiIcon.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const user = computed(() => snapshot.value?.user)
const profile = computed(() => user.value?.profile || { revision: 0, phone: '', employeeNo: '', hasAvatar: false })

const phone = ref('')
const employeeNo = ref('')
const avatarPayload = ref<string | null | undefined>(undefined)
const previewDataUrl = ref('')
const readingImage = ref(false)
const savingProfile = ref(false)
const profileFeedback = ref('')
const invalidField = ref<'phone' | 'employeeNo' | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const logoutFormRef = ref<HTMLFormElement | null>(null)

watch(
  profile,
  value => {
    phone.value = value.phone || ''
    employeeNo.value = value.employeeNo || ''
    avatarPayload.value = undefined
    previewDataUrl.value = ''
  },
  { immediate: true },
)

const avatarSrc = computed(() => {
  if (avatarPayload.value === null) return ''
  if (previewDataUrl.value) return previewDataUrl.value
  if (profile.value.hasAvatar) return `/api/profile-avatar?v=${profile.value.revision}`
  return ''
})

const hasAvatar = computed(() => Boolean(avatarSrc.value))
const isDirty = computed(
  () =>
    avatarPayload.value !== undefined ||
    phone.value.trim() !== (profile.value.phone || '') ||
    employeeNo.value.trim() !== (profile.value.employeeNo || ''),
)

function clearAvatar() {
  avatarPayload.value = profile.value.hasAvatar || previewDataUrl.value ? null : undefined
  previewDataUrl.value = ''
  if (fileInputRef.value) fileInputRef.value.value = ''
  profileFeedback.value = ''
}

async function onPickAvatar(event: Event) {
  const input = event.target as HTMLInputElement
  const imageFile = input.files?.[0]
  if (!imageFile) return
  let url = ''
  readingImage.value = true
  profileFeedback.value = ''
  try {
    if (imageFile.size > 5 * 1024 * 1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(imageFile.type)) {
      throw new Error('请选择 5 MB 以内的 JPG、PNG 或 WebP 图片。')
    }
    const image = new Image()
    url = URL.createObjectURL(imageFile)
    image.src = url
    await image.decode()
    const size = Math.min(image.naturalWidth, image.naturalHeight)
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = 192
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('无法读取图片，请重新选择。')
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, 192, 192)
    ctx.drawImage(
      image,
      (image.naturalWidth - size) / 2,
      (image.naturalHeight - size) / 2,
      size,
      size,
      0,
      0,
      192,
      192,
    )
    const dataUrl = canvas.toDataURL('image/jpeg', 0.85)
    avatarPayload.value = dataUrl.split(',')[1]
    previewDataUrl.value = dataUrl
    profileFeedback.value = '头像已选，保存后生效。'
  } catch (error) {
    profileFeedback.value =
      error instanceof Error && error.name === 'EncodingError'
        ? '图片无法读取，请重新选择。'
        : error instanceof Error
          ? error.message
          : '图片无法读取，请重新选择。'
  } finally {
    if (url) URL.revokeObjectURL(url)
    readingImage.value = false
    input.value = ''
  }
}

async function submitProfile() {
  if (!user.value || !isDirty.value || readingImage.value || savingProfile.value) return
  const cleanPhone = phone.value.trim()
  const cleanNo = employeeNo.value.trim()
  if (cleanPhone && !/^1[3-9]\d{9}$/.test(cleanPhone)) {
    invalidField.value = 'phone'
    profileFeedback.value = '请填写 11 位国内手机号。'
    return
  }
  if (cleanNo && !/^[A-Za-z0-9_-]{1,32}$/.test(cleanNo)) {
    invalidField.value = 'employeeNo'
    profileFeedback.value = '工号可使用字母、数字、下划线和连字符。'
    return
  }
  invalidField.value = null
  savingProfile.value = true
  profileFeedback.value = '正在保存…'
  try {
    const updated = await academyApi.saveProfile({
      phone: cleanPhone,
      employeeNo: cleanNo,
      avatar: avatarPayload.value,
      revision: profile.value.revision,
    })
    if (snapshot.value) {
      snapshot.value.user.profile = updated
    }
    avatarPayload.value = undefined
    previewDataUrl.value = ''
    profileFeedback.value = '个人资料已保存'
  } catch (error) {
    profileFeedback.value = error instanceof Error ? error.message : '保存失败，请重试。'
  } finally {
    savingProfile.value = false
  }
}

async function handleLogout() {
  const ok = await flushStudyBeforeLogout()
  if (!ok) {
    profileFeedback.value = '进度尚未同步，请稍后重试退出'
    return
  }
  logoutFormRef.value?.submit()
}

// WeChat notifications state & polling
const wechatState = ref<WechatStatus['state']>('unbound')
const wechatLoaded = ref(false)
const wechatBusy = ref(false)
const wechatDisconnecting = ref(false)
const wechatFeedback = ref('')
const wechatLoadFailed = ref(false)
const attemptId = ref('')
const qrImage = ref('')
const scanHint = ref('用本人微信扫码并确认连接。')
const showPin = ref(false)
const pinInput = ref('')
const pinInputRef = ref<HTMLInputElement | null>(null)

let qrExpires = 0
let verificationPin = ''
let pollTimer: number | undefined
let refreshTimer: number | undefined
let alive = true
const wechatController = new AbortController()

const wechatStateLabels: Record<WechatStatus['state'], string> = {
  unbound: '未连接',
  'needs-message': '待激活',
  ready: '已连接',
  expired: '连接已失效',
}
const wechatOutcomeLabels: Record<string, string> = {
  pending: '已排队',
  sending: '发送中',
  accepted: '微信已接收',
  rejected: '微信拒绝接收',
  expired: '连接已失效',
  unknown: '发送结果待确认',
}

const wechatBadgeLabel = computed(() => {
  if (!wechatLoaded.value) return '正在读取'
  return attemptId.value ? '待扫码' : wechatStateLabels[wechatState.value] || '连接状态未知'
})

const wechatBadgeTone = computed(() => {
  if (wechatState.value === 'ready' && !attemptId.value) return 'success'
  if (wechatState.value === 'needs-message' || wechatState.value === 'expired' || attemptId.value) return 'amber'
  return 'neutral'
})

function closeWechatSetup() {
  if (pollTimer !== undefined) window.clearTimeout(pollTimer)
  attemptId.value = ''
  qrImage.value = ''
  showPin.value = false
  pinInput.value = ''
  verificationPin = ''
}

function scheduleWechatRefresh(delay: number) {
  if (refreshTimer !== undefined) window.clearTimeout(refreshTimer)
  refreshTimer = window.setTimeout(() => {
    if (alive && !attemptId.value && !wechatDisconnecting.value) void refreshWechat()
  }, delay)
}

function applyWechatInfo(info: WechatStatus, showLast = true) {
  if (!alive) return
  wechatLoaded.value = true
  wechatLoadFailed.value = false
  wechatState.value = info.state
  if (info.state === 'needs-message') {
    wechatFeedback.value = '请用本人微信给 ClawBot 发一条单聊消息，连接就绪后可发送测试。'
  } else if (info.state === 'expired') {
    wechatFeedback.value = '请重新扫码，恢复微信提醒。'
  } else if (showLast && info.last && wechatOutcomeLabels[info.last.state]) {
    wechatFeedback.value = `最近一条提醒 · ${wechatOutcomeLabels[info.last.state]}`
  } else if (showLast) {
    wechatFeedback.value = ''
  }
  if (info.state === 'needs-message' || (info.last && ['pending', 'sending'].includes(info.last.state))) {
    scheduleWechatRefresh(4000)
  }
}

async function refreshWechat() {
  if (!user.value?.wechatNotices) return
  try {
    const info = await academyApi.wechatStatus(wechatController.signal)
    applyWechatInfo(info)
  } catch (error) {
    if (!wechatController.signal.aborted && alive) {
      wechatLoaded.value = true
      wechatLoadFailed.value = true
      wechatFeedback.value = error instanceof Error ? error.message : '读取微信状态失败。'
    }
  }
}

async function startWechatBind() {
  if (wechatBusy.value) return
  wechatBusy.value = true
  try {
    const result = await academyApi.wechatBind()
    if (!alive) return
    attemptId.value = result.id
    qrExpires = Date.now() + 300000
    scanHint.value = '用本人微信扫码并确认连接。'
    qrImage.value = result.image
    wechatFeedback.value = ''
    void pollWechatQr(result.id)
  } catch (error) {
    if (alive) wechatFeedback.value = error instanceof Error ? error.message : '生成二维码失败。'
  } finally {
    wechatBusy.value = false
  }
}

async function pollWechatQr(id: string) {
  if (!alive || id !== attemptId.value) return
  if (Date.now() >= qrExpires) {
    closeWechatSetup()
    wechatFeedback.value = '二维码已过期，请重新生成。'
    return
  }
  try {
    const result = await academyApi.wechatPoll({ id, pin: verificationPin })
    if (!alive || id !== attemptId.value) return
    if (result.status === 'confirmed') {
      closeWechatSetup()
      applyWechatInfo({ state: 'needs-message' })
      return
    }
    if (result.status === 'expired' || result.status === 'already-bound') {
      closeWechatSetup()
      wechatFeedback.value =
        result.status === 'expired'
          ? '二维码已过期，请重新生成。'
          : '微信已绑定。请核对现有 ClawBot 连接后重试。'
      return
    }
    if (result.status === 'pin') {
      verificationPin = ''
      showPin.value = true
      scanHint.value = '请输入微信在手机上显示的验证码。'
      window.setTimeout(() => pinInputRef.value?.focus(), 0)
      return
    }
    if (result.status === 'scanned') {
      verificationPin = ''
      showPin.value = false
      scanHint.value = '已扫码，请在微信里确认连接。'
    }
  } catch (error) {
    if (!alive || id !== attemptId.value) return
    wechatFeedback.value = error instanceof Error ? error.message : '轮询状态失败。'
  }
  pollTimer = window.setTimeout(() => void pollWechatQr(id), 2500)
}

function submitWechatPin() {
  verificationPin = pinInput.value
  showPin.value = false
  if (attemptId.value) void pollWechatQr(attemptId.value)
}

async function sendWechatTest() {
  if (wechatBusy.value) return
  wechatBusy.value = true
  try {
    const result = await academyApi.wechatTest()
    applyWechatInfo(result)
    wechatFeedback.value = '测试消息已排队。'
    scheduleWechatRefresh(2500)
  } catch (error) {
    if (alive) wechatFeedback.value = error instanceof Error ? error.message : '发送测试失败。'
  } finally {
    wechatBusy.value = false
  }
}

async function confirmDisconnectWechat() {
  if (wechatBusy.value) return
  wechatBusy.value = true
  try {
    await academyApi.wechatDisconnect()
    wechatDisconnecting.value = false
    applyWechatInfo({ state: 'unbound' })
    wechatFeedback.value = '已断开微信连接'
  } catch (error) {
    if (alive) wechatFeedback.value = error instanceof Error ? error.message : '断开连接失败。'
  } finally {
    wechatBusy.value = false
  }
}

onMounted(() => {
  if (user.value?.wechatNotices) void refreshWechat()
})

onBeforeUnmount(() => {
  alive = false
  wechatController.abort()
  if (pollTimer !== undefined) window.clearTimeout(pollTimer)
  if (refreshTimer !== undefined) window.clearTimeout(refreshTimer)
})
</script>

<template>
  <template v-if="user">
    <PageHeader title="个人设置" />

    <div class="profile-layout">
      <form id="profile-form" class="panel pad profile-form" aria-labelledby="profile-heading" @submit.prevent="submitProfile">
        <h2 id="profile-heading">个人资料</h2>
        <div class="profile-photo">
          <span id="photo-preview" class="avatar profile-large">
            <img v-if="avatarSrc" :src="avatarSrc" alt="" />
            <template v-else>{{ user.name.slice(-1) }}</template>
          </span>
          <div class="profile-person">
            <strong>{{ user.name }}</strong>
            <small>JPG、PNG 或 WebP，最多 5 MB</small>
          </div>
          <div class="actions profile-photo-actions">
            <UiButton :disabled="readingImage || savingProfile" @click="fileInputRef?.click()">更换头像</UiButton>
            <button
              v-if="hasAvatar"
              type="button"
              class="linkbtn"
              :disabled="readingImage || savingProfile"
              @click="clearAvatar"
            >
              恢复默认
            </button>
          </div>
          <input
            ref="fileInputRef"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            hidden
            @change="onPickAvatar"
          />
        </div>

        <div class="formgrid">
          <label class="field">
            手机号
            <input
              v-model="phone"
              type="tel"
              name="phone"
              autocomplete="tel"
              inputmode="numeric"
              maxlength="11"
              placeholder="请输入 11 位手机号"
              :aria-invalid="invalidField === 'phone' || undefined"
              @input="invalidField = null; profileFeedback = ''"
            />
          </label>
          <label class="field">
            工号
            <input
              v-model="employeeNo"
              name="employeeNo"
              maxlength="32"
              placeholder="请输入工号"
              :aria-invalid="invalidField === 'employeeNo' || undefined"
              @input="invalidField = null; profileFeedback = ''"
            />
          </label>
        </div>

        <div class="profile-save">
          <span id="profile-feedback" role="status">{{ profileFeedback }}</span>
          <UiButton primary type="submit" :disabled="!isDirty || readingImage || savingProfile">保存修改</UiButton>
        </div>
      </form>

      <section class="panel pad profile-identity" aria-labelledby="profile-account-heading">
        <h2 id="profile-account-heading">账号信息</h2>
        <dl>
          <div><dt>登录账号</dt><dd>{{ user.id }}</dd></div>
          <div><dt>所属部门</dt><dd>{{ user.dept }}</dd></div>
          <div><dt>账号角色</dt><dd>{{ shownRoles(user.roles).join('、') }}</dd></div>
        </dl>
        <div class="actions profile-account-actions">
          <a class="btn" href="/change-password"><UiIcon name="shield" />修改密码</a>
          <form ref="logoutFormRef" method="post" action="/logout" @submit.prevent="handleLogout">
            <UiButton icon="logout" type="submit">退出登录</UiButton>
          </form>
        </div>
      </section>

      <section v-if="user.wechatNotices" class="panel pad profile-wechat" aria-labelledby="wechat-notice-heading">
        <div class="profile-wechat-head">
          <div class="profile-wechat-copy">
            <div class="profile-wechat-title">
              <h2 id="wechat-notice-heading">微信提醒</h2>
              <span id="wechat-state" class="chip" :class="wechatBadgeTone">{{ wechatBadgeLabel }}</span>
            </div>
            <p class="muted">接收学习任务指派、到期和催办提醒。</p>
          </div>
          <div id="wechat-actions" class="actions">
            <UiButton v-if="wechatLoadFailed" :disabled="wechatBusy" @click="refreshWechat">重新读取</UiButton>
            <template v-else-if="wechatLoaded">
              <UiButton
                v-if="(wechatState === 'unbound' || wechatState === 'expired') && !attemptId"
                primary
                :disabled="wechatBusy"
                @click="startWechatBind"
              >
                {{ wechatState === 'expired' ? '重新连接' : '扫码连接' }}
              </UiButton>
              <UiButton v-if="wechatState === 'ready'" :disabled="wechatBusy" @click="sendWechatTest">发送测试</UiButton>
              <template v-if="wechatState !== 'unbound' && wechatState !== 'expired'">
                <template v-if="wechatDisconnecting">
                  <UiButton :disabled="wechatBusy" @click="confirmDisconnectWechat">确认断开</UiButton>
                  <button
                    type="button"
                    class="linkbtn"
                    :disabled="wechatBusy"
                    @click="wechatDisconnecting = false; void refreshWechat()"
                  >
                    取消
                  </button>
                </template>
                <button
                  v-else
                  type="button"
                  class="linkbtn"
                  :disabled="wechatBusy"
                  @click="wechatDisconnecting = true; wechatFeedback = '断开后，学习任务提醒会继续出现在站内。'"
                >
                  断开连接
                </button>
              </template>
            </template>
          </div>
        </div>

        <div v-if="attemptId && qrImage" id="wechat-setup" class="wechat-setup">
          <img :src="qrImage" width="184" height="184" alt="微信连接二维码" />
          <div>
            <p id="wechat-scan-hint">{{ scanHint }}</p>
            <form v-if="showPin" id="wechat-pin" @submit.prevent="submitWechatPin">
              <label class="field">
                微信验证码
                <input
                  ref="pinInputRef"
                  v-model="pinInput"
                  name="pin"
                  inputmode="numeric"
                  autocomplete="one-time-code"
                  maxlength="12"
                  pattern="[0-9]{1,12}"
                  required
                />
              </label>
              <UiButton primary type="submit">验证</UiButton>
            </form>
            <button
              type="button"
              class="linkbtn"
              @click="closeWechatSetup(); wechatFeedback = ''"
            >
              收起二维码
            </button>
          </div>
        </div>

        <p id="wechat-feedback" class="muted" role="status" aria-live="polite">{{ wechatFeedback }}</p>
      </section>
    </div>
  </template>
</template>
