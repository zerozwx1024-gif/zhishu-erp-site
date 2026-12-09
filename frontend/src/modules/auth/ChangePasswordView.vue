<script setup>
import { ElMessage } from 'element-plus'
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { authApi } from './auth.api'
import { useAuthStore } from './auth.store'
import { useTabsStore } from '@/app/layout/tabs.store'

const router = useRouter()
const auth = useAuthStore()
const tabs = useTabsStore()
const formRef = ref()
const submitting = ref(false)
const form = reactive({
  currentPassword: '',
  newPassword: '',
  confirmPassword: '',
})

function validateNewPassword(rule, value, callback) {
  if (!value) return callback(new Error('请输入新密码'))
  if (value.length < 8) return callback(new Error('新密码至少 8 位'))
  if (value === form.currentPassword) {
    return callback(new Error('新密码不能与当前密码相同'))
  }
  callback()
}

function validateConfirmPassword(rule, value, callback) {
  if (!value) return callback(new Error('请再次输入新密码'))
  if (value !== form.newPassword) {
    return callback(new Error('两次输入的新密码不一致'))
  }
  callback()
}

const rules = {
  currentPassword: [
    { required: true, message: '请输入当前密码', trigger: 'blur' },
  ],
  newPassword: [
    { required: true, validator: validateNewPassword, trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, validator: validateConfirmPassword, trigger: 'blur' },
  ],
}

async function submit() {
  if (submitting.value) return
  try {
    await formRef.value?.validate()
  } catch {
    return
  }
  submitting.value = true
  try {
    await authApi.changePassword(
      form.currentPassword,
      form.newPassword,
    )
    auth.clearSession()
    tabs.reset()
    ElMessage.success('密码已修改，请使用新密码重新登录')
    router.replace('/login')
  } catch (error) {
    const data = error?.response?.data
    const message = Array.isArray(data?.new_password)
      ? data.new_password.join('；')
      : data?.detail || data?.current_password || '密码修改失败'
    ElMessage.error(Array.isArray(message) ? message.join('；') : message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="page password-page">
    <el-card shadow="never" class="workspace-card password-card">
      <template #header>
        <div>
          <h2>修改登录密码</h2>
          <p>临时密码或首次登录必须先设置新密码，修改后需要重新登录。</p>
        </div>
      </template>
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        autocomplete="off"
        @submit.prevent="submit"
      >
        <el-form-item label="当前密码" prop="currentPassword">
          <el-input
            v-model="form.currentPassword"
            type="password"
            show-password
            autocomplete="current-password"
          />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input
            v-model="form.newPassword"
            type="password"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-button
          class="password-submit"
          type="primary"
          native-type="submit"
          :loading="submitting"
        >
          保存新密码
        </el-button>
      </el-form>
    </el-card>
  </section>
</template>

<style scoped>
.password-page {
  display: grid;
  min-height: 60vh;
  place-items: center;
}

.password-card {
  width: min(520px, 100%);
}

.password-card h2 {
  margin: 0;
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-lg);
}

.password-card p {
  margin: 8px 0 0;
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-sm);
}

.password-submit {
  width: 100%;
  margin-top: 8px;
}
</style>
