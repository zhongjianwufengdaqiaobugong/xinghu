<template>
  <div class="dashboard">
    <div class="stat-grid">
      <el-card shadow="hover" class="stat-card" v-for="item in statCards" :key="item.label" :style="{ borderTop: `3px solid ${item.color}`, cursor: 'pointer' }" @click="router.push(item.route)">
        <div class="stat-icon" :style="{ background: item.color + '15', color: item.color }">
          <el-icon :size="24"><component :is="item.icon" /></el-icon>
        </div>
        <div class="stat-value">{{ item.value }}</div>
        <div class="stat-label">{{ item.label }}</div>
      </el-card>
    </div>

    <el-row :gutter="20" style="margin-top:20px">
      <el-col :span="16">
        <el-card shadow="hover">
          <template #header><span style="font-weight:600">进行中的任务</span></template>
          <el-table :data="activeTasks" stripe>
            <el-table-column prop="title" label="任务名称" />
            <el-table-column prop="task_type" label="类型" width="100">
              <template #default="{ row }">
                <el-tag :type="row.task_type === 'register' ? 'primary' : 'success'">
                  {{ row.task_type === 'register' ? '首次建档' : '家访' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="进度" width="200">
              <template #default="{ row }">
                <template v-if="row.progress">
                  <el-progress :percentage="row.progress.percent" :stroke-width="16" :text-inside="true" />
                  <div v-if="row.task_type === 'register'" style="font-size:13px;color:#909399;margin-top:4px">
                    {{ row.progress.completed_rooms }}/{{ row.progress.total_rooms }} 小组完成 · 已建档 {{ row.progress.registered_assets }} 个档案
                  </div>
                  <div v-else style="font-size:13px;color:#909399;margin-top:4px">
                    {{ row.progress.confirmed + row.progress.missing }}/{{ row.progress.total }} 学生已家访
                  </div>
                </template>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120">
              <template #default="{ row }">
                <el-button size="small" type="primary" link @click="viewProgress(row)" v-if="row.progress">查看进度</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <template #header><span style="font-weight:600">待审核学生</span></template>
          <div v-if="pendingAssets.length === 0" class="empty-tip">暂无待审核学生</div>
          <div v-for="asset in pendingAssets.slice(0, 8)" :key="asset.id" class="pending-item">
            <div class="pending-name">{{ asset.name }}</div>
            <div class="pending-room">{{ asset.room_name || asset.room_number }} · {{ asset.used_by ? '监护人: ' + asset.used_by : asset.registered_by }}</div>
          </div>
          <el-button v-if="pendingAssets.length > 0" type="primary" link style="margin-top:12px" @click="$router.push('/assets?status=pending')">查看全部</el-button>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import api from '../api'

const router = useRouter()
const userStore = useUserStore()
const stats = ref({})
const tasks = ref([])
const pendingAssets = ref([])
const riskCounts = ref({ high: 0, critical: 0 })

const statCards = computed(() => [
  { label: '服务队', value: stats.value.total_areas || 0, icon: 'OfficeBuilding', color: '#667eea', route: '/areas' },
  { label: '小组', value: stats.value.total_rooms || 0, icon: 'House', color: '#f59e0b', route: '/rooms' },
  { label: '人员', value: stats.value.total_employees || 0, icon: 'UserFilled', color: '#10b981', route: '/employees' },
  { label: '学生', value: stats.value.total_assets || 0, icon: 'Briefcase', color: '#ef4444', route: '/assets' },
  { label: '进行中任务', value: stats.value.active_tasks || 0, icon: 'List', color: '#8b5cf6', route: '/tasks' },
  { label: '待审核', value: stats.value.pending_approvals || 0, icon: 'Bell', color: '#f97316', route: '/assets?status=pending' },
  { label: '高风险', value: riskCounts.value.high + riskCounts.value.critical, icon: 'Warning', color: '#dc2626', route: '/risk-dashboard' },
])

const activeTasks = computed(() => tasks.value.filter(t => t.status === 'active'))

async function loadData() {
  const oc = userStore.orgCode
  if (!oc) return
  const [s, t, p, r] = await Promise.allSettled([
    api.get(`/admin/${oc}/dashboard`),
    api.get(`/admin/${oc}/tasks`),
    api.get(`/admin/${oc}/assets`, { params: { status: 'pending' } }),
    api.get(`/assessment/${oc}/risk-dashboard`)
  ])
  if (s.status === 'fulfilled') stats.value = s.value
  if (t.status === 'fulfilled') tasks.value = t.value
  if (p.status === 'fulfilled') pendingAssets.value = p.value
  if (r.status === 'fulfilled') riskCounts.value = { high: r.value.high_count || 0, critical: r.value.critical_count || 0 }
}

function viewProgress(task) {
  router.push(`/inventory/${task.id}`)
}

onMounted(loadData)
</script>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 16px;
}
.stat-card { border-radius: 12px; overflow: hidden; }
.stat-card :deep(.el-card__body) { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 18px 8px; text-align: center; }
.stat-icon { width: 44px; height: 44px; border-radius: 10px; display: flex; align-items: center; justify-content: center; margin-bottom: 8px; }
.stat-value { font-size: 28px; font-weight: 700; color: #303133; line-height: 1.2; }
.stat-label { font-size:14px; color: #909399; margin-top: 4px; white-space: nowrap; }
.empty-tip { text-align: center; color: #c0c4cc; padding: 40px 0; }
.pending-item { display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid #f0f0f0; }
.pending-name { font-weight: 500; color: #303133; }
.pending-room { font-size:14px; color: #909399; }
</style>
