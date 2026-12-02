<script setup>
import { Lock, User } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import companyLogoUrl from '@/assets/company-logo-transparent.png'
import { authApi } from './auth.api'
import { useAuthStore } from './auth.store'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const formRef = ref()
const loading = ref(false)
const form = reactive({
  username: '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入登录账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入登录密码', trigger: 'blur' }],
}

async function submit() {
  await formRef.value.validate()
  loading.value = true
  try {
    const { data } = await authApi.login(form)
    auth.setSession(data.token, data.account)
    ElMessage.success(`欢迎回来，${auth.displayName}`)
    if (data.account?.must_change_password) {
      router.replace('/change-password')
      return
    }
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    router.replace(redirect)
  } catch (error) {
    ElMessage.error(error?.response?.data?.detail || '登录失败，请稍后重试')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <img
          class="brand-mark"
          :src="companyLogoUrl"
          alt="指数 ERP Logo"
        />
        <div class="login-brand-copy">
          <strong>指数 ERP</strong>
          <span>企业管理后台</span>
        </div>
      </div>

      <h2>登录系统</h2>
      <p>使用账号管理中的登录账号和密码进入系统。</p>

      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" autocomplete="off" @submit.prevent>
        <el-form-item label="登录账号" prop="username">
          <el-input
            v-model="form.username"
            size="large"
            placeholder="请输入登录账号"
            autocomplete="username"
          >
            <template #prefix>
              <el-icon><User /></el-icon>
            </template>
          </el-input>
        </el-form-item>
        <el-form-item label="登录密码" prop="password">
          <el-input
            v-model="form.password"
            size="large"
            type="password"
            show-password
            placeholder="请输入登录密码"
            autocomplete="current-password"
            @keyup.enter="submit"
          >
            <template #prefix>
              <el-icon><Lock /></el-icon>
            </template>
          </el-input>
        </el-form-item>
        <el-button class="login-submit" type="primary" size="large" :loading="loading" @click="submit">
          登录
        </el-button>
      </el-form>

      <div class="login-footer">
        指数 ERP v0.0.0
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  display: grid;
  min-height: 100vh;
  padding: 24px;
  place-items: center;
  background:
    radial-gradient(circle at 15% 20%, rgba(37, 99, 235, 0.35), transparent 32%),
    radial-gradient(circle at 85% 80%, rgba(14, 165, 233, 0.18), transparent 30%),
    #0f172a;
}

.login-card {
  width: min(400px, 100%);
  padding: 36px;
  border: 1px solid rgba(255, 255, 255, 0.65);
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 28px 70px rgba(2, 6, 23, 0.35);
}

.login-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 30px;
}

.login-brand-copy {
  display: flex;
  flex-direction: column;
}

.login-brand-copy strong {
  color: #111827;
  font-size: 16px;
}

.login-brand-copy span {
  color: #94a3b8;
  font-size: 12px;
}

.login-card h2 {
  margin: 0;
  color: #111827;
  font-size: 24px;
  font-weight: 650;
}

.login-card p {
  margin: 8px 0 26px;
  color: #6b7280;
  font-size: 13px;
}

.login-submit {
  width: 100%;
  margin-top: 6px;
}

.login-footer {
  margin-top: 22px;
  color: #9ca3af;
  font-size: 12px;
  text-align: center;
}

@media (max-width: 480px) {
  .login-card {
    padding: 28px 22px;
  }
}
</style>
