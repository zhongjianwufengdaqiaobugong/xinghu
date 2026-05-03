<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <div style="display:flex;align-items:center;gap:12px">
        <el-select v-model="filterAreaId" placeholder="筛选服务队" clearable style="width:200px" @change="loadRooms">
          <el-option v-for="a in areas" :key="a.id" :label="a.name" :value="a.id" />
        </el-select>
        <el-button v-if="selectedIds.length > 0" type="danger" @click="batchDelete">
          <el-icon><Delete /></el-icon>删除选中({{ selectedIds.length }})
        </el-button>
        <el-popconfirm title="确认删除全部小组？此操作不可撤销！" @confirm="deleteAll" v-if="rooms.length > 0">
          <template #reference>
            <el-button type="danger" plain><el-icon><Delete /></el-icon>删除全部</el-button>
          </template>
        </el-popconfirm>
      </div>
      <div>
        <el-button type="primary" @click="showAdd = true"><el-icon><Plus /></el-icon>新增小组</el-button>
        <el-button type="success" @click="showBatch = true"><el-icon><DocumentAdd /></el-icon>批量新增</el-button>
      </div>
    </div>
    <el-table :data="rooms" stripe v-loading="loading" @selection-change="onSelectionChange" ref="tableRef">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="area_name" label="服务队" width="120" />
      <el-table-column prop="number" label="小组编号" width="100" />
      <el-table-column prop="name" label="小组名称" width="120">
        <template #default="{ row }">{{ row.name || '-' }}</template>
      </el-table-column>
      <el-table-column prop="floor" label="年级" width="80" />
      <el-table-column prop="employee_count" label="人数" width="80" />
      <el-table-column label="人员">
        <template #default="{ row }">
          <el-tag v-for="name in row.employees" :key="name" size="small" style="margin:2px">{{ name }}</el-tag>
          <span v-if="!row.employees?.length" style="color:#c0c4cc">未分配</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180">
        <template #default="{ row }">
          <div class="action-btns">
            <el-button class="action-btn" type="primary" @click="editRoom(row)"><el-icon><Edit /></el-icon>编辑</el-button>
            <el-popconfirm title="确认删除?" @confirm="deleteRoom(row.id)">
              <template #reference><el-button class="action-btn" type="danger"><el-icon><Delete /></el-icon>删除</el-button></template>
            </el-popconfirm>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <!-- Add/Edit Room -->
    <el-dialog v-model="showAdd" :title="editingId ? '编辑小组' : '新增小组'" width="450px" @close="resetForm">
      <el-form :model="form" label-width="80px">
        <el-form-item label="所属服务队">
          <el-select v-model="form.area_id" placeholder="选择服务队">
            <el-option v-for="a in areas" :key="a.id" :label="a.name" :value="a.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="小组编号">
          <el-input v-model="form.number" placeholder="输入小组编号" />
          <div class="suggestions" v-if="!form.number">
            <span class="sug-label">示例：</span>
            <span class="sug-tag" @click="form.number = 'QC001'">QC001</span>
          </div>
        </el-form-item>
        <el-form-item label="小组名称">
          <el-input v-model="form.name" placeholder="小组名称（可选）" />
          <div class="suggestions" v-if="!form.name">
            <span class="sug-label">示例：</span>
            <span class="sug-tag" @click="form.name = '第一小组'">第一小组</span>
          </div>
        </el-form-item>
        <el-form-item label="年级"><el-input-number v-model="form.floor" :min="1" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveRoom">保存</el-button>
      </template>
    </el-dialog>

    <!-- Batch Add -->
    <el-dialog v-model="showBatch" title="批量新增小组" width="450px">
      <el-form :model="batchForm" label-width="80px">
        <el-form-item label="所属服务队">
          <el-select v-model="batchForm.area_id" placeholder="选择服务队">
            <el-option v-for="a in areas" :key="a.id" :label="a.name" :value="a.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="年级"><el-input-number v-model="batchForm.floor" :min="1" /></el-form-item>
        <el-form-item label="数量"><el-input-number v-model="batchForm.count" :min="1" :max="50" /></el-form-item>
        <el-form-item label="起始编号"><el-input-number v-model="batchForm.start_number" :min="1" />
          <div class="form-tip">如年级1则默认从101开始</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showBatch = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="batchAdd">批量创建</el-button>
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
const areas = ref([])
const rooms = ref([])
const loading = ref(false)
const saving = ref(false)
const showAdd = ref(false)
const showBatch = ref(false)
const editingId = ref(null)
const filterAreaId = ref(null)
const selectedIds = ref([])
const tableRef = ref(null)

const form = reactive({ area_id: null, number: '', name: '', floor: 1 })
const batchForm = reactive({ area_id: null, floor: 1, count: 10, start_number: null })

async function loadAreas() { areas.value = await api.get(`/admin/${oc}/areas`) }
async function loadRooms() {
  loading.value = true
  try {
    const params = filterAreaId.value ? { area_id: filterAreaId.value } : {}
    rooms.value = await api.get(`/admin/${oc}/rooms`, { params })
  } finally { loading.value = false }
}

function onSelectionChange(rows) {
  selectedIds.value = rows.map(r => r.id)
}

function editRoom(row) {
  editingId.value = row.id; form.area_id = row.area_id; form.number = row.number; form.name = row.name || ''; form.floor = row.floor || 1; showAdd.value = true
}
function resetForm() { editingId.value = null; form.area_id = null; form.number = ''; form.name = ''; form.floor = 1 }

async function saveRoom() {
  if (!form.area_id || !form.number.trim()) return ElMessage.warning('请填写完整')
  saving.value = true
  try {
    if (editingId.value) {
      await api.put(`/admin/${oc}/rooms/${editingId.value}`, { area_id: form.area_id, name: form.name, number: form.number, floor: form.floor })
    } else {
      await api.post(`/admin/${oc}/rooms`, form)
    }
    ElMessage.success('保存成功'); showAdd.value = false; resetForm(); loadRooms()
  } finally { saving.value = false }
}

async function batchAdd() {
  if (!batchForm.area_id) return ElMessage.warning('请选择服务队')
  saving.value = true
  try {
    const res = await api.post(`/admin/${oc}/rooms/batch`, batchForm)
    ElMessage.success(res.message); showBatch.value = false; loadRooms()
  } finally { saving.value = false }
}

async function deleteRoom(id) {
  try {
    await api.delete(`/admin/${oc}/rooms/${id}`); ElMessage.success('删除成功'); loadRooms()
  } catch (e) { /* handled by interceptor */ }
}

async function batchDelete() {
  try {
    await ElMessageBox.confirm(`确认删除选中的 ${selectedIds.value.length} 个小组？`, '批量删除', { type: 'warning' })
    await api.post(`/admin/${oc}/rooms/batch-delete`, { room_ids: selectedIds.value })
    ElMessage.success(`成功删除 ${selectedIds.value.length} 个小组`)
    selectedIds.value = []
    loadRooms()
  } catch (e) { /* cancelled or error */ }
}

async function deleteAll() {
  try {
    await ElMessageBox.confirm('确认删除全部小组？此操作不可恢复！', '删除全部', { type: 'error', confirmButtonText: '确认删除全部' })
    await ElMessageBox.confirm('再次确认：删除后数据无法恢复，是否继续？', '二次确认', { type: 'error' })
    const allIds = rooms.value.map(r => r.id)
    await api.post(`/admin/${oc}/rooms/batch-delete`, { room_ids: allIds })
    ElMessage.success(`成功删除全部 ${allIds.length} 个小组`)
    selectedIds.value = []
    loadRooms()
  } catch (e) { /* error */ }
}

onMounted(() => { loadAreas(); loadRooms() })
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; margin-bottom: 16px; }
.form-tip { font-size:14px; color: #909399; margin-top: 4px; }
.action-btns { display: flex; gap: 6px; }
.action-btn { border-radius: 8px; font-size:15px; padding: 8px 14px; height: 34px; }
.suggestions { margin-top: 6px; display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.sug-label { font-size:14px; color: #909399; }
.sug-tag { font-size:14px; color: #409eff; background: #ecf5ff; border: 1px solid #d9ecff; border-radius: 4px; padding: 2px 8px; cursor: pointer; transition: all 0.2s; }
.sug-tag:hover { background: #409eff; color: #fff; }
</style>
