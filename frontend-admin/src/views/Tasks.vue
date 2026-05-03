<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <span></span>
      <el-button type="primary" @click="openCreateDialog"><el-icon><Plus /></el-icon>发布任务</el-button>
    </div>
    <el-table :data="activeTasks" stripe v-loading="loading" style="width:100%" :header-cell-style="{whiteSpace:'nowrap'}">
      <el-table-column prop="title" label="任务名称" />
      <el-table-column label="类型" align="center">
        <template #default="{ row }">
          <el-tag :type="row.task_type === 'register' ? 'primary' : 'success'" size="small">{{ row.task_type === 'register' ? '建档' : '家访' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" align="center">
        <template #default><el-tag size="small" type="warning">进行中</el-tag></template>
      </el-table-column>
      <el-table-column label="密码" align="center" prop="public_password" />
      <el-table-column label="进度" align="center">
        <template #default="{ row }">
          <span v-if="row.progress" style="cursor:pointer;color:#409eff;font-weight:600" @click="loadTasks">{{ row.progress.percent }}%</span>
          <span v-else style="color:#c0c4cc">-</span>
        </template>
      </el-table-column>
      <el-table-column label="详情" align="center" width="160">
        <template #default="{ row }">
          <template v-if="row.progress">
            <template v-if="row.task_type === 'register'">
              <span style="color:#909399">{{ row.progress.completed_rooms }}/{{ row.progress.total_rooms }}服务队</span>
            </template>
            <template v-else>
              <span style="color:#909399">{{ row.progress.confirmed + row.progress.missing }}/{{ row.progress.total }}学生</span>
            </template>
          </template>
          <span v-else style="color:#c0c4cc">-</span>
        </template>
      </el-table-column>
      <el-table-column label="二维码" align="center">
        <template #default="{ row }">
          <el-button size="small" type="primary" link @click="showQR(row)" v-if="row.qr_code_path">查看</el-button>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" align="center">
        <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" align="center">
        <template #default="{ row }">
          <el-button size="small" type="primary" link @click="goProgress(row)">进度</el-button>
          <el-popconfirm title="确认结束任务？密码将失效" @confirm="endTask(row.id)">
            <template #reference><el-button size="small" type="warning" link>结束</el-button></template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-divider v-if="finishedTasks.length > 0" content-position="left"><span style="color:#909399">已结束的任务</span></el-divider>

    <el-table v-if="finishedTasks.length > 0" :data="finishedTasks" stripe style="width:100%" :header-cell-style="{whiteSpace:'nowrap'}">
      <el-table-column prop="title" label="任务名称" />
      <el-table-column label="类型" align="center">
        <template #default="{ row }">
          <el-tag :type="row.task_type === 'register' ? 'primary' : 'success'" size="small">{{ row.task_type === 'register' ? '建档' : '家访' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" align="center">
        <template #default="{ row }">
          <el-tag size="small" :type="row.status === 'completed' ? 'success' : 'info'">
            {{ row.status === 'completed' ? '已完成' : '已取消' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="密码" align="center" prop="public_password" />
      <el-table-column label="进度" align="center">
        <template #default="{ row }">
          <span v-if="row.progress" style="color:#909399">{{ row.progress.percent }}%</span>
          <span v-else style="color:#c0c4cc">-</span>
        </template>
      </el-table-column>
      <el-table-column label="二维码" align="center">
        <template #default="{ row }">
          <el-button size="small" type="primary" link @click="showQR(row)" v-if="row.qr_code_path">查看</el-button>
        </template>
      </el-table-column>
      <el-table-column label="创建时间" align="center">
        <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" align="center">
        <template #default="{ row }">
          <el-button size="small" type="primary" link @click="goProgress(row)">进度</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- Create Task -->
    <el-dialog v-model="showAdd" title="发布任务" width="480px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="任务类型">
          <el-radio-group v-model="form.task_type" @change="onTypeChange">
            <el-radio value="register">首次建档</el-radio>
            <el-radio value="inventory">家访</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="任务名称" v-if="form.task_type === 'inventory'">
          <el-input v-model="form.title" placeholder="输入任务名称" />
          <div class="suggestions" v-if="!form.title">
            <span class="sug-label">建议：</span>
            <span class="sug-tag" v-for="s in taskSuggestions" :key="s" @click="form.title = s">{{ s }}</span>
          </div>
        </el-form-item>
        <el-form-item label="任务名称" v-else>
          <el-input v-model="form.title" disabled />
        </el-form-item>
        <el-form-item label="公共密码"><el-input v-model="form.public_password" placeholder="狮友登录时需要输入" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="createTask">发布</el-button>
      </template>
    </el-dialog>

    <!-- QR Code Preview -->
    <el-dialog v-model="showQRDialog" title="任务二维码" width="360px">
      <div style="text-align:center">
        <img :src="qrCodeUrl" style="width:240px;height:240px" />
        <p style="margin-top:12px;color:#606266;font-size:14px">狮友扫此二维码进入任务</p>
      </div>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const router = useRouter()
const userStore = useUserStore()
const oc = userStore.orgCode
const tasks = ref([])
const activeTasks = computed(() => tasks.value.filter(t => t.status === 'active'))
const finishedTasks = computed(() => tasks.value.filter(t => t.status !== 'active'))
const loading = ref(false)
const saving = ref(false)
const showAdd = ref(false)
const showQRDialog = ref(false)
const qrCodeUrl = ref('')
const form = reactive({ title: '首次建档', task_type: 'register', public_password: '' })

const currentYear = new Date().getFullYear()
const quarter = Math.ceil((new Date().getMonth() + 1) / 3)
const taskSuggestions = [
  `${currentYear}年第${['一','二','三','四'][quarter - 1]}季度家访`,
  `${currentYear}年${{ 1:'上', 2:'上', 3:'下', 4:'下' }[quarter]}半年家访`,
  `${currentYear}年度家访`,
]

function formatDate(d) {
  if (!d) return '-'
  const dt = new Date(d)
  const M = dt.getMonth() + 1, D = dt.getDate(), h = dt.getHours(), m = dt.getMinutes()
  return `${M}/${D} ${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}`
}

function onTypeChange(val) {
  if (val === 'register') form.title = '首次建档'
  else form.title = ''
}

function openCreateDialog() {
  form.task_type = 'register'
  form.title = '首次建档'
  form.public_password = ''
  showAdd.value = true
}

async function loadTasks() {
  loading.value = true
  try { tasks.value = await api.get(`/admin/${oc}/tasks`) } finally { loading.value = false }
}

async function createTask() {
  if (!form.title.trim() || !form.public_password.trim()) return ElMessage.warning('请填写完整')

  // 前端校验：不能同时存在两个进行中的首次建档任务
  if (form.task_type === 'register') {
    const activeRegister = tasks.value.find(t => t.task_type === 'register' && t.status === 'active')
    if (activeRegister) return ElMessage.warning('已有进行中的首次建档任务，请先结束后再发布新任务')
  }

  saving.value = true
  try {
    await api.post(`/admin/${oc}/tasks`, { ...form, need_review: 0 })
    ElMessage.success('任务发布成功')
    showAdd.value = false
    loadTasks()
  } finally { saving.value = false }
}

async function endTask(id) {
  await api.put(`/admin/${oc}/tasks/${id}/complete`); ElMessage.success('任务已结束'); loadTasks()
}

function goProgress(row) {
  router.push(`/inventory/${row.id}`)
}

function showQR(task) {
  qrCodeUrl.value = task.qr_code_path; showQRDialog.value = true
}

onMounted(loadTasks)
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; margin-bottom: 16px; }
.suggestions { margin-top: 6px; display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.sug-label { font-size: 14px; color: #909399; }
.sug-tag { font-size: 14px; color: #409eff; background: #ecf5ff; border: 1px solid #d9ecff; border-radius: 4px; padding: 2px 8px; cursor: pointer; transition: all 0.2s; }
.sug-tag:hover { background: #409eff; color: #fff; }
</style>
