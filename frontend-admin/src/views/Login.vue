<template>
  <div class="login-container">
    <div class="login-card">
      <div class="login-header">
        <h1>星护</h1>
        <p>公益儿童成长数字档案平台</p>
      </div>
      <el-form ref="formRef" :model="form" :rules="rules" @submit.prevent="handleLogin">
        <el-form-item prop="org_code">
          <el-input v-model="form.org_code" placeholder="单位编码" prefix-icon="OfficeBuilding" size="large" />
        </el-form-item>
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" prefix-icon="User" size="large" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" placeholder="密码" prefix-icon="Lock" size="large" show-password />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" size="large" style="width:100%" :loading="loading" @click="handleLogin">登 录</el-button>
        </el-form-item>
      </el-form>
    </div>
    <div class="footer-icp">
      <a href="https://beian.miit.gov.cn/" target="_blank">鲁ICP备2026014219号</a>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import api from '../api'

const router = useRouter()
const userStore = useUserStore()
const formRef = ref(null)
const loading = ref(false)

const form = reactive({ org_code: '', username: '', password: '' })
const rules = {
  org_code: [{ required: true, message: '请输入单位编码', trigger: 'blur' }],
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

async function handleLogin() {
  try { await formRef.value.validate() } catch { return }
  loading.value = true
  try {
    const res = await api.post('/admin/login', { username: form.username, password: form.password, org_code: form.org_code })
    userStore.setLogin(res.access_token, { role: res.role, org_code: res.org_code, org_name: res.org_name })
    router.push('/')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-container { min-height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); position: relative; }
.login-card { width: 480px; padding: 48px 44px; background: #fff; border-radius: 16px; box-shadow: 0 20px 60px rgba(0,0,0,0.15); }
.login-header { text-align: center; margin-bottom: 36px; }
.login-header h1 { font-size: 36px; color: #303133; margin-bottom: 10px; }
.login-header p { color: #909399; font-size: 15px; }
.login-card :deep(.el-input__wrapper) { padding: 6px 14px; }
.login-card :deep(.el-input__inner) { font-size: 16px; height: 28px; }
.login-card :deep(.el-input__prefix .el-icon) { font-size: 18px; }
.login-card :deep(.el-button) { font-size: 16px; height: 46px; }
.login-card :deep(.el-form-item) { margin-bottom: 24px; }
.footer-icp { position: absolute; bottom: 20px; left: 0; right: 0; text-align: center; font-size:14px; }
.footer-icp a { color: rgba(255,255,255,0.6); text-decoration: none; }
.footer-icp a:hover { color: rgba(255,255,255,0.9); }
</style>
