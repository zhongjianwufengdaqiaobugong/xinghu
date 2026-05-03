import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/task-entry/:orgCode/:taskId', name: 'TaskEntry', component: () => import('../views/TaskEntry.vue') },
  { path: '/login/:orgCode/:taskId', name: 'Login', component: () => import('../views/Login.vue') },
  { path: '/register/:orgCode', name: 'Register', component: () => import('../views/Register.vue') },
  { path: '/inventory/:orgCode', name: 'Inventory', component: () => import('../views/Inventory.vue') },
  { path: '/inventory-scan/:orgCode', name: 'InventoryScan', component: () => import('../views/InventoryScan.vue') },
  { path: '/asset/:orgCode/:assetId', name: 'AssetScan', component: () => import('../views/AssetScan.vue') },
  { path: '/student-profile/:orgCode/:assetId', name: 'StudentProfileEdit', component: () => import('../views/StudentProfileEdit.vue') },
  { path: '/family-background/:orgCode/:assetId', name: 'FamilyBackgroundNew', component: () => import('../views/FamilyBackgroundForm.vue') },
  { path: '/family-background/:orgCode/:assetId/:bgId', name: 'FamilyBackgroundEdit', component: () => import('../views/FamilyBackgroundForm.vue') },
  { path: '/done', name: 'Done', component: () => import('../views/Done.vue') },
  { path: '/assessment-entry/:orgCode', name: 'AssessmentEntry', component: () => import('../views/AssessmentEntry.vue') },
  { path: '/assessment/:orgCode/:assetId', name: 'Assessment', component: () => import('../views/Assessment.vue') },
]

export default createRouter({ history: createWebHashHistory(), routes })
