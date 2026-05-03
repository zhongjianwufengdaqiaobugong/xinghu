import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue')
  },
  {
    path: '/',
    component: () => import('../views/Layout.vue'),
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', name: 'Dashboard', component: () => import('../views/Dashboard.vue'), meta: { title: '仪表盘' } },
      { path: 'batch-import', name: 'BatchImport', component: () => import('../views/BatchImport.vue'), meta: { title: '批量导入' } },
      { path: 'areas', name: 'Areas', component: () => import('../views/Areas.vue'), meta: { title: '服务队管理' } },
      { path: 'rooms', name: 'Rooms', component: () => import('../views/Rooms.vue'), meta: { title: '小组管理' } },
      { path: 'employees', name: 'Employees', component: () => import('../views/Employees.vue'), meta: { title: '人员管理' } },
      { path: 'categories', name: 'Categories', component: () => import('../views/Categories.vue'), meta: { title: '学生类别' } },
      { path: 'tasks', name: 'Tasks', component: () => import('../views/Tasks.vue'), meta: { title: '任务管理' } },
      { path: 'assets', name: 'Assets', component: () => import('../views/Assets.vue'), meta: { title: '学生档案' } },
      { path: 'asset-import', redirect: '/batch-import' },
      { path: 'qrcodes', name: 'QRCodes', component: () => import('../views/QRCodes.vue'), meta: { title: '学生二维码' } },
      { path: 'inventory/:taskId', name: 'InventoryProgress', component: () => import('../views/InventoryProgress.vue'), meta: { title: '家访进度' } },
      { path: 'assessment-manage', name: 'AssessmentManage', component: () => import('../views/AssessmentManage.vue'), meta: { title: '评估管理' } },
      { path: 'risk-dashboard', name: 'RiskDashboard', component: () => import('../views/RiskDashboard.vue'), meta: { title: '风险预警' } },
      { path: 'growth-archive/:assetId', name: 'GrowthArchive', component: () => import('../views/GrowthArchive.vue'), meta: { title: '成长档案' } },
      { path: 'admin-assessment/:assetId', name: 'AdminAssessment', component: () => import('../views/AdminAssessment.vue'), meta: { title: '发起评估' } },
    ]
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  if (to.path !== '/login' && !token) {
    next('/login')
  } else {
    next()
  }
})

export default router
