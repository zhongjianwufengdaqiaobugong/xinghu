<template>
  <el-container v-if="isAuthed" class="layout-container">
    <el-aside :width="isCollapsed ? '64px' : '150px'" class="layout-aside" :style="{ background: currentTheme.sidebar }">
      <div class="logo" @click="isCollapsed = !isCollapsed">
        <el-icon :size="24"><Odometer /></el-icon>
        <span v-show="!isCollapsed" class="logo-text">星护</span>
      </div>
      <div v-show="!isCollapsed" class="theme-bar">
        <div
          v-for="t in themes" :key="t.name"
          class="theme-dot"
          :style="{ background: t.dot }"
          :class="{ active: currentTheme.name === t.name }"
          :title="t.label"
          @click="setTheme(t)"
        ></div>
      </div>
      <el-menu :default-active="currentRoute" :collapse="isCollapsed" router
        :background-color="currentTheme.sidebar" text-color="#ffffffb3" active-text-color="#fff" class="aside-menu">
        <el-menu-item index="/dashboard"><el-icon><svg viewBox="0 0 1024 1024" width="1em" height="1em" fill="currentColor"><path d="M512 85.333C276.267 85.333 85.333 276.267 85.333 512c0 141.227 68.693 266.453 174.507 344.747a42.667 42.667 0 0 0 48.853-69.974C217.6 722.133 170.667 621.227 170.667 512c0-188.587 152.746-341.333 341.333-341.333S853.333 323.413 853.333 512c0 109.227-46.933 210.133-138.027 274.773a42.667 42.667 0 0 0 48.854 69.974C869.973 778.453 938.667 653.227 938.667 512c0-235.733-190.934-426.667-426.667-426.667z"/><path d="M512 298.667a42.667 42.667 0 0 0-42.667 42.666v42.667a42.667 42.667 0 0 0 85.334 0v-42.667A42.667 42.667 0 0 0 512 298.667zM298.667 512a42.667 42.667 0 0 0-42.667-42.667h-42.667a42.667 42.667 0 0 0 0 85.334H256A42.667 42.667 0 0 0 298.667 512zM810.667 469.333h-42.667a42.667 42.667 0 0 0 0 85.334h42.667a42.667 42.667 0 0 0 0-85.334zM354.56 384.853a42.667 42.667 0 0 0 0-60.16l-30.187-30.186a42.667 42.667 0 1 0-60.16 60.16l30.187 30.186a42.667 42.667 0 0 0 60.16 0zM699.627 294.507a42.667 42.667 0 0 0-60.16 0l-30.187 30.186a42.667 42.667 0 0 0 60.16 60.16l30.187-30.186a42.667 42.667 0 0 0 0-60.16zM542.293 489.387l90.507-90.507a42.667 42.667 0 1 0-60.16-60.16l-90.507 90.507a85.333 85.333 0 1 0 60.16 60.16zM512 512a42.667 42.667 0 1 1 0-85.333 42.667 42.667 0 0 1 0 85.333z"/></svg></el-icon><span>仪表盘</span></el-menu-item>
        <el-sub-menu index="base">
          <template #title><el-icon><Setting /></el-icon><span>基础数据</span></template>
          <el-menu-item index="/batch-import">批量导入</el-menu-item>
          <el-menu-item index="/areas">服务队管理</el-menu-item>
          <el-menu-item index="/rooms">小组管理</el-menu-item>
          <el-menu-item index="/employees">人员管理</el-menu-item>
          <el-menu-item index="/categories">学生类别</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/tasks"><el-icon><List /></el-icon><span>任务管理</span></el-menu-item>
        <el-menu-item index="/assets"><el-icon><Briefcase /></el-icon><span>学生档案</span></el-menu-item>
        <el-menu-item index="/qrcodes"><el-icon><Printer /></el-icon><span>学生二维码</span></el-menu-item>
        <el-sub-menu index="assessment">
          <template #title><el-icon><DataAnalysis /></el-icon><span>评估管理</span></template>
          <el-menu-item index="/assessment-manage">评估管理</el-menu-item>
          <el-menu-item index="/risk-dashboard">风险预警</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="layout-header" :style="{ borderBottom: `2px solid ${currentTheme.accent}` }">
        <div class="header-left">
          <span class="page-title">{{ currentTitle }}</span>
        </div>
        <div class="header-right">
          <span class="org-name">{{ userStore.orgName || '' }}</span>
          <el-dropdown @command="handleCommand">
            <el-avatar :size="36" :style="{ cursor: 'pointer', background: currentTheme.accent }">
              <el-icon><User /></el-icon>
            </el-avatar>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="changePwd">修改密码</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      <el-main class="layout-main">
        <router-view />
      </el-main>
    </el-container>

    <!-- Change Password Dialog -->
    <el-dialog v-model="showPwdDialog" title="修改密码" width="400px" :close-on-click-modal="false">
      <el-form :model="pwdForm" label-width="80px">
        <el-form-item label="原密码">
          <el-input v-model="pwdForm.old_password" type="password" show-password placeholder="请输入原密码" />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="pwdForm.new_password" type="password" show-password placeholder="至少6位" />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="pwdForm.confirm_password" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showPwdDialog = false">取消</el-button>
        <el-button type="primary" :loading="pwdSaving" @click="submitChangePwd">确认修改</el-button>
      </template>
    </el-dialog>
  </el-container>
</template>

<script setup>
import { ref, computed, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const isCollapsed = ref(false)
const isAuthed = computed(() => !!localStorage.getItem('token'))

const themes = [
  { name: 'dark',   label: '深蓝黑', sidebar: '#001529', accent: '#409eff', dot: '#001529' },
  { name: 'blue',   label: '经典蓝', sidebar: '#003a8c', accent: '#1677ff', dot: '#003a8c' },
  { name: 'indigo', label: '靛紫',   sidebar: '#283593', accent: '#5c6bc0', dot: '#283593' },
  { name: 'teal',   label: '青绿',   sidebar: '#00695c', accent: '#26a69a', dot: '#00695c' },
  { name: 'wine',   label: '酒红',   sidebar: '#5d0025', accent: '#c62828', dot: '#5d0025' },
  { name: 'gray',   label: '石墨灰', sidebar: '#37474f', accent: '#607d8b', dot: '#37474f' },
]

const saved = localStorage.getItem('xh_theme')
const currentTheme = ref(themes.find(t => t.name === saved) || themes[0])

function setTheme(t) {
  currentTheme.value = t
  localStorage.setItem('xh_theme', t.name)
}

const currentRoute = computed(() => route.path)
const currentTitle = computed(() => route.meta?.title || '仪表盘')

function handleCommand(cmd) {
  if (cmd === 'logout') {
    userStore.logout()
    router.push('/login')
  } else if (cmd === 'changePwd') {
    pwdForm.old_password = ''
    pwdForm.new_password = ''
    pwdForm.confirm_password = ''
    showPwdDialog.value = true
  }
}

const showPwdDialog = ref(false)
const pwdSaving = ref(false)
const pwdForm = reactive({ old_password: '', new_password: '', confirm_password: '' })

async function submitChangePwd() {
  if (!pwdForm.old_password) return ElMessage.warning('请输入原密码')
  if (!pwdForm.new_password || pwdForm.new_password.length < 6) return ElMessage.warning('新密码至少6位')
  if (pwdForm.new_password !== pwdForm.confirm_password) return ElMessage.warning('两次输入的新密码不一致')
  pwdSaving.value = true
  try {
    const oc = userStore.orgCode
    const token = localStorage.getItem('token')
    const body = new FormData()
    body.append('old_password', pwdForm.old_password)
    body.append('new_password', pwdForm.new_password)
    const res = await fetch(`/api/admin/${oc}/change-password`, {
      method: 'PUT', headers: { 'Authorization': `Bearer ${token}` }, body
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || '修改失败')
    ElMessage.success('密码修改成功，请重新登录')
    showPwdDialog.value = false
    userStore.logout()
    router.push('/login')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    pwdSaving.value = false
  }
}
</script>

<style scoped>
.layout-container { min-height: 100vh; }
.layout-aside { transition: width 0.3s, background 0.3s; overflow-x: hidden; overflow-y: auto; }
.layout-aside::-webkit-scrollbar { width: 4px; }
.layout-aside::-webkit-scrollbar-thumb { background: #ffffff33; border-radius: 2px; }
.layout-aside::-webkit-scrollbar-track { background: transparent; }
.logo { height: 48px; display: flex; align-items: center; justify-content: center; gap: 6px; color: #fff; cursor: pointer; border-bottom: 1px solid #ffffff1a; }
.logo-text { font-size: 16px; font-weight: 600; white-space: nowrap; }
.theme-bar { display: flex; justify-content: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid #ffffff1a; }
.theme-dot { width: 16px; height: 16px; border-radius: 50%; cursor: pointer; border: 2px solid transparent; transition: all 0.2s; box-shadow: 0 0 0 1px #ffffff55; }
.theme-dot:hover { transform: scale(1.2); box-shadow: 0 0 0 2px #ffffffaa; }
.theme-dot.active { border-color: #fff; box-shadow: 0 0 0 2px #fff; transform: scale(1.15); }
.aside-menu { border-right: none; }
.aside-menu:not(.el-menu--collapse) { width: 150px; }
.aside-menu .el-menu-item, .aside-menu .el-sub-menu__title { font-size: 15px; height: 48px; line-height: 48px; }
.aside-menu .el-sub-menu .el-menu-item { padding-left: 42px !important; font-size: 15px; height: 44px; line-height: 44px; }
.layout-header { display: flex; align-items: center; justify-content: space-between; background: #fdfcfa; box-shadow: 0 1px 4px rgba(0,0,0,0.06); padding: 0 24px; }
.page-title { font-size: 20px; font-weight: 600; color: #303133; }
.header-right { display: flex; align-items: center; gap: 16px; }
.org-name { color: #606266; font-size: 16px; }
.layout-main { padding: 20px; background: #f3f2ef; }
</style>
