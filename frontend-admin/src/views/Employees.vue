<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <div style="display:flex;align-items:center;gap:12px">
        <span style="font-size:15px;font-weight:600;color:#303133">共 <span style="color:#409eff;font-size:18px">{{ employees.length }}</span> 名狮友</span>
        <el-select v-model="filterRoomId" placeholder="筛选小组" clearable style="width:200px" @change="loadEmployees">
          <el-option v-for="r in rooms" :key="r.id" :label="`${r.number} ${r.name || ''}`" :value="r.id" />
        </el-select>
        <el-button v-if="selectedIds.length > 0" type="danger" @click="batchDelete">
          <el-icon><Delete /></el-icon>删除选中({{ selectedIds.length }})
        </el-button>
        <el-popconfirm title="确认删除全部人员？此操作不可撤销！" @confirm="deleteAll" v-if="employees.length > 0">
          <template #reference>
            <el-button type="danger" plain><el-icon><Delete /></el-icon>删除全部</el-button>
          </template>
        </el-popconfirm>
      </div>
      <div style="display:flex;gap:8px">
        <el-button type="primary" @click="showAdd = true"><el-icon><Plus /></el-icon>新增人员</el-button>
        <el-button @click="downloadTemplate"><el-icon><Download /></el-icon>下载模板</el-button>
        <el-upload :show-file-list="false" accept=".xlsx,.xls" :before-upload="uploadFile">
          <el-button type="success"><el-icon><Upload /></el-icon>批量导入</el-button>
        </el-upload>
      </div>
    </div>

    <!-- Import result -->
    <el-alert v-if="importResult" :title="importResult.message" type="success" show-icon :closable="true" style="margin-bottom:12px" @close="importResult = null" />
    <div v-if="importResult?.errors?.length" style="margin-bottom:12px">
      <el-alert v-for="(err, i) in importResult.errors" :key="i" :title="err" type="warning" :closable="false" style="margin-bottom:4px" />
    </div>

    <el-table :data="employees" stripe v-loading="loading" @selection-change="onSelectionChange">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="name" label="姓名" width="120" />
      <el-table-column label="小组" width="120">
        <template #default="{ row }">{{ row.room_name || row.room_number || '-' }}</template>
      </el-table-column>
      <el-table-column prop="area_name" label="服务队" width="120" />
      <el-table-column label="操作" width="120">
        <template #default="{ row }">
          <el-popconfirm title="确认删除?" @confirm="deleteEmp(row.id)">
            <template #reference><el-button class="action-btn" type="danger"><el-icon><Delete /></el-icon>删除</el-button></template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showAdd" title="新增人员" width="400px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="所属小组">
          <el-select v-model="form.room_id" placeholder="选择小组" filterable>
            <el-option v-for="r in rooms" :key="r.id" :label="`${r.number} ${r.name || ''}`" :value="r.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="姓名"><el-input v-model="form.name" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveEmp">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useUserStore } from '../stores/user'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const userStore = useUserStore()
const oc = userStore.orgCode
const rooms = ref([])
const employees = ref([])
const loading = ref(false)
const saving = ref(false)
const showAdd = ref(false)
const filterRoomId = ref(null)
const selectedIds = ref([])
const form = reactive({ room_id: null, name: '' })
const importResult = ref(null)

async function loadRooms() { rooms.value = await api.get(`/admin/${oc}/rooms`) }
async function loadEmployees() {
  loading.value = true
  try {
    const params = filterRoomId.value ? { room_id: filterRoomId.value } : {}
    employees.value = await api.get(`/admin/${oc}/employees`, { params })
  } finally { loading.value = false }
}

function onSelectionChange(rows) {
  selectedIds.value = rows.map(r => r.id)
}

async function saveEmp() {
  if (!form.room_id || !form.name.trim()) return ElMessage.warning('请填写完整')
  saving.value = true
  try {
    await api.post(`/admin/${oc}/employees`, form)
    ElMessage.success('添加成功'); showAdd.value = false; form.room_id = null; form.name = ''; loadEmployees()
  } finally { saving.value = false }
}

async function deleteEmp(id) {
  try {
    await api.delete(`/admin/${oc}/employees/${id}`); ElMessage.success('删除成功'); loadEmployees()
  } catch (e) { /* handled by interceptor */ }
}

async function batchDelete() {
  try {
    await ElMessageBox.confirm(`确认删除选中的 ${selectedIds.value.length} 名人员？`, '批量删除', { type: 'warning' })
    const res = await api.post(`/admin/${oc}/employees/batch-delete`, { emp_ids: selectedIds.value })
    ElMessage.success(res.message)
    selectedIds.value = []
    loadEmployees()
  } catch (e) { /* cancelled or handled */ }
}

async function deleteAll() {
  try {
    await ElMessageBox.confirm('确认删除全部人员？此操作不可恢复！', '删除全部', { type: 'error', confirmButtonText: '确认删除全部' })
    await ElMessageBox.confirm('再次确认：删除后数据无法恢复，是否继续？', '二次确认', { type: 'error' })
    const allIds = employees.value.map(r => r.id)
    const res = await api.post(`/admin/${oc}/employees/batch-delete`, { emp_ids: allIds })
    ElMessage.success(res.message)
    selectedIds.value = []
    loadEmployees()
  } catch (e) { /* cancelled or error */ }
}

async function uploadFile(file) {
  const formData = new FormData()
  formData.append('file', file)
  try {
    const res = await api.post(`/admin/${oc}/batch-import`, formData, { headers: { 'Content-Type': 'multipart/form-data' } })
    importResult.value = res
    ElMessage.success(res.message)
    loadRooms()
    loadEmployees()
  } catch (e) { /* handled by interceptor */ }
  return false
}

function downloadTemplate() {
  const token = localStorage.getItem('token')
  fetch(`/api/admin/${oc}/import-template`, {
    headers: { 'Authorization': `Bearer ${token}` }
  }).then(res => {
    if (!res.ok) throw new Error('下载失败')
    return res.blob()
  }).then(blob => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = '批量导入模板.xlsx'
    a.click()
    URL.revokeObjectURL(a.href)
  }).catch(() => { ElMessage.error('下载模板失败') })
}

onMounted(() => { loadRooms(); loadEmployees() })
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.action-btn { border-radius: 8px; font-size:15px; padding: 8px 14px; height: 34px; }
</style>
