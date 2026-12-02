<script setup>
import { ArrowDown, Lock, SwitchButton } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { authApi } from '@/modules/auth/auth.api'
import { useAuthStore } from '@/modules/auth/auth.store'
import { invalidateAmazonImportViewCache } from '@/modules/online/online.api'
import { clearColumnWidthCache } from '@/shared/ui/columnResize'
import { useTabsStore } from './tabs.store'

const router = useRouter()
const auth = useAuthStore()
const tabs = useTabsStore()

const avatarInput = ref(null)
const accountArea = ref(null)
const menuOpen = ref(false)
let hoverCloseTimer = null

const passwordDialogOpen = ref(false)
const passwordSubmitting = ref(false)
const passwordFormRef = ref(null)
const passwordForm = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
})

function chooseAvatar() {
  avatarInput.value?.click()
}

function cancelHoverClose() {
  if (hoverCloseTimer) {
    clearTimeout(hoverCloseTimer)
    hoverCloseTimer = null
  }
}

function scheduleHoverClose() {
  if (hoverCloseTimer) return
  hoverCloseTimer = window.setTimeout(() => {
    hoverCloseTimer = null
    menuOpen.value = false
  }, 200)
}

function toggleMenu() {
  cancelHoverClose()
  menuOpen.value = !menuOpen.value
}

function closeMenu() {
  cancelHoverClose()
  menuOpen.value = false
}

function handleOutsidePointer(event) {
  if (!menuOpen.value) return
  const area = accountArea.value
  const target = event.target
  if (area && area.contains(target)) return
  if (target instanceof Element && target.closest('.account-menu-popper')) return
  closeMenu()
}

function handleHoverTarget(event) {
  if (!menuOpen.value) return
  const target = event.target
  if (!(target instanceof Element)) return
  if (accountArea.value?.contains(target) || target.closest('.account-menu-popper')) {
    cancelHoverClose()
    return
  }
  scheduleHoverClose()
}

function handleDocumentMouseLeave() {
  if (menuOpen.value) scheduleHoverClose()
}

function handleEscape(event) {
  if (event.key === 'Escape') closeMenu()
}

onMounted(() => {
  document.addEventListener('pointerdown', handleOutsidePointer, true)
  document.addEventListener('mouseover', handleHoverTarget, true)
  document.documentElement.addEventListener('mouseleave', handleDocumentMouseLeave)
  document.addEventListener('keydown', handleEscape)
})

onBeforeUnmount(() => {
  cancelHoverClose()
  document.removeEventListener('pointerdown', handleOutsidePointer, true)
  document.removeEventListener('mouseover', handleHoverTarget, true)
  document.documentElement.removeEventListener('mouseleave', handleDocumentMouseLeave)
  document.removeEventListener('keydown', handleEscape)
})

function resizeAvatar(file) {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file)
    const image = new Image()
    image.onload = () => {
      URL.revokeObjectURL(objectUrl)
      const side = Math.min(image.naturalWidth, image.naturalHeight)
      if (!side) {
        reject(new Error('图片尺寸无效'))
        return
      }
      const canvas = document.createElement('canvas')
      canvas.width = 256
      canvas.height = 256
      const context = canvas.getContext('2d')
      if (!context) {
        reject(new Error('无法处理图片'))
        return
      }
      context.fillStyle = '#ffffff'
      context.fillRect(0, 0, 256, 256)
      context.drawImage(
        image,
        (image.naturalWidth - side) / 2,
        (image.naturalHeight - side) / 2,
        side,
        side,
        0,
        0,
        256,
        256,
      )
      resolve(canvas.toDataURL('image/jpeg', 0.86))
    }
    image.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      reject(new Error('图片读取失败'))
    }
    image.src = objectUrl
  })
}

async function handleAvatarChange(event) {
  const input = event.target
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    ElMessage.error('请选择图片文件')
    return
  }
  if (file.size > 8 * 1024 * 1024) {
    ElMessage.error('图片不能超过 8MB')
    return
  }
  try {
    const dataUrl = await resizeAvatar(file)
    await auth.updateAvatar(dataUrl)
    ElMessage.success('头像已更新')
  } catch (error) {
    ElMessage.error(error?.message || '头像更新失败')
  }
}

function validateNewPassword(rule, value, callback) {
  if (!value) {
    callback(new Error('请输入新密码'))
    return
  }
  if (value.length < 8) {
    callback(new Error('新密码至少 8 位'))
    return
  }
  if (value === passwordForm.currentPassword) {
    callback(new Error('新密码不能与当前密码相同'))
    return
  }
  callback()
}

function validateConfirmPassword(rule, value, callback) {
  if (!value) {
    callback(new Error('请再次输入新密码'))
    return
  }
  if (value !== passwordForm.newPassword) {
    callback(new Error('两次输入的新密码不一致'))
    return
  }
  callback()
}

const passwordRules = {
  currentPassword: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  newPassword: [{ required: true, validator: validateNewPassword, trigger: 'blur' }],
  confirmPassword: [{ required: true, validator: validateConfirmPassword, trigger: 'blur' }],
}

function readError(error, fallback) {
  const data = error?.response?.data
  if (!data || typeof data !== 'object') return fallback
  if (typeof data.detail === 'string') return data.detail
  const values = Object.values(data)
  for (const value of values) {
    if (Array.isArray(value) && value.length) return String(value[0])
    if (typeof value === 'string') return value
  }
  return fallback
}

function openPasswordDialog() {
  closeMenu()
  passwordDialogOpen.value = true
}

function resetPasswordForm() {
  passwordForm.currentPassword = ''
  passwordForm.newPassword = ''
  passwordForm.confirmPassword = ''
  passwordFormRef.value?.clearValidate()
}

async function submitPasswordChange() {
  if (passwordSubmitting.value) return
  try {
    await passwordFormRef.value?.validate()
  } catch {
    return
  }

  passwordSubmitting.value = true
  try {
    await authApi.changePassword(passwordForm.currentPassword, passwordForm.newPassword)
  } catch (error) {
    passwordSubmitting.value = false
    ElMessage.error(readError(error, '密码修改失败，请稍后重试'))
    return
  }

  passwordSubmitting.value = false
  passwordDialogOpen.value = false
  ElMessage.success('密码已修改，请使用新密码重新登录')
  auth.clearSession()
  invalidateAmazonImportViewCache()
  clearColumnWidthCache()
  tabs.reset()
  router.replace('/login')
}

async function handleLogout() {
  closeMenu()
  try {
    await ElMessageBox.confirm('确定退出当前账号吗？', '退出登录', {
      type: 'warning',
      confirmButtonText: '退出',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await authApi.logout()
  } catch {
    // Local cleanup still makes the browser session unusable if the service is offline.
  }
  auth.clearSession()
  invalidateAmazonImportViewCache()
  clearColumnWidthCache()
  tabs.reset()
  ElMessage.success('已退出登录')
  router.replace('/login')
}
</script>

<template>
  <div ref="accountArea" class="account-area">
    <div
      class="account-avatar-trigger"
      role="button"
      tabindex="0"
      title="点击更换头像"
      aria-label="更换头像"
      @click.stop="chooseAvatar"
      @keydown.enter.prevent="chooseAvatar"
      @keydown.space.prevent="chooseAvatar"
    >
      <el-avatar :size="24" :src="auth.avatar || undefined" class="account-avatar">
        {{ auth.avatarText }}
      </el-avatar>
      <input
        ref="avatarInput"
        class="account-avatar-input"
        type="file"
        accept="image/png,image/jpeg,image/webp"
        @change="handleAvatarChange"
      />
    </div>

    <div
      class="account-chip"
      role="button"
      tabindex="0"
      aria-haspopup="menu"
      :aria-expanded="menuOpen ? 'true' : 'false'"
      @click="toggleMenu"
      @keydown.enter.prevent="toggleMenu"
      @keydown.space.prevent="toggleMenu"
    >
      <strong class="account-name">{{ auth.displayName }}</strong>
      <el-icon class="account-arrow">
        <ArrowDown />
      </el-icon>
    </div>

    <el-popover
      :visible="menuOpen"
      trigger="click"
      virtual-triggering
      :virtual-ref="accountArea"
      placement="bottom-end"
      :width="180"
      :show-arrow="false"
      :offset="10"
      popper-class="account-menu-popper"
    >
      <div class="account-menu" role="menu">
        <div class="account-menu-meta">
          <span class="account-username">{{ auth.account?.username }}</span>
          <span class="account-role">{{ auth.accountRole }}</span>
        </div>
        <div class="account-menu-divider"></div>
        <button type="button" class="account-menu-item" role="menuitem" @click="openPasswordDialog">
          <el-icon><Lock /></el-icon>
          修改密码
        </button>
        <button type="button" class="account-menu-item" role="menuitem" @click="handleLogout">
          <el-icon><SwitchButton /></el-icon>
          退出登录
        </button>
      </div>
    </el-popover>

    <el-dialog
      v-model="passwordDialogOpen"
      title="修改密码"
      width="420px"
      align-center
      modal-class="password-dialog-overlay"
      :close-on-click-modal="false"
      :close-on-press-escape="!passwordSubmitting"
      :show-close="!passwordSubmitting"
      @closed="resetPasswordForm"
    >
      <el-form
        ref="passwordFormRef"
        :model="passwordForm"
        :rules="passwordRules"
        label-width="92px"
        autocomplete="off"
        @submit.prevent
      >
        <el-form-item label="当前密码" prop="currentPassword">
          <el-input
            v-model="passwordForm.currentPassword"
            type="password"
            show-password
            autocomplete="current-password"
            placeholder="请输入当前登录密码"
          />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input
            v-model="passwordForm.newPassword"
            type="password"
            show-password
            autocomplete="new-password"
            placeholder="至少 8 位"
          />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmPassword">
          <el-input
            v-model="passwordForm.confirmPassword"
            type="password"
            show-password
            autocomplete="new-password"
            placeholder="请再次输入新密码"
            @keyup.enter="submitPasswordChange"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="passwordSubmitting" @click="passwordDialogOpen = false">
          取消
        </el-button>
        <el-button type="primary" :loading="passwordSubmitting" @click="submitPasswordChange">
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>
