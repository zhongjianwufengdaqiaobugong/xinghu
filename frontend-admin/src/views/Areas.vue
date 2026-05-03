<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <div style="display:flex;align-items:center;gap:12px">
        <el-button v-if="selectedIds.length > 0" type="danger" @click="batchDelete">
          <el-icon><Delete /></el-icon>删除选中({{ selectedIds.length }})
        </el-button>
        <el-popconfirm title="确认删除全部服务队？此操作不可撤销！" @confirm="deleteAll" v-if="areas.length > 0">
          <template #reference>
            <el-button type="danger" plain><el-icon><Delete /></el-icon>删除全部</el-button>
          </template>
        </el-popconfirm>
      </div>
      <el-button type="primary" @click="showAdd = true"><el-icon><Plus /></el-icon>新增服务队</el-button>
    </div>
    <el-table :data="areas" stripe v-loading="loading" @selection-change="onSelectionChange">
      <el-table-column type="selection" width="50" />
      <el-table-column prop="name" label="服务队名称" />
      <el-table-column prop="room_count" label="服务队数" />
      <el-table-column label="操作">
        <template #default="{ row }">
          <div class="action-btns">
            <el-button class="action-btn" type="primary" @click="editArea(row)"><el-icon><Edit /></el-icon>编辑</el-button>
            <el-popconfirm title="确认删除?" @confirm="deleteArea(row.id)">
              <template #reference><el-button class="action-btn" type="danger"><el-icon><Delete /></el-icon>删除</el-button></template>
            </el-popconfirm>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showAdd" :title="editingId ? '编辑服务队' : '新增服务队'" width="400px" @close="resetForm">
      <el-form :model="form" label-width="80px">
        <el-form-item label="服务队名称">
          <el-input v-model="form.name" placeholder="输入服务队名称" />
          <div class="suggestions" v-if="!form.name">
            <span class="sug-label">建议：</span>
            <span class="sug-tag" @click="form.name = '前程服务队'">前程服务队</span>
            <span class="sug-tag" @click="form.name = '启航服务队'">启航服务队</span>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveArea">保存</el-button>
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
const loading = ref(false)
const saving = ref(false)
const showAdd = ref(false)
const editingId = ref(null)
const selectedIds = ref([])
const form = reactive({ name: '', sort_order: 0 })

async function loadAreas() {
  loading.value = true
  try { areas.value = await api.get(`/admin/${oc}/areas`) } finally { loading.value = false }
}

function onSelectionChange(rows) {
  selectedIds.value = rows.map(r => r.id)
}

function editArea(row) {
  editingId.value = row.id
  form.name = row.name
  form.sort_order = row.sort_order
  showAdd.value = true
}

function resetForm() {
  editingId.value = null
  form.name = ''
  form.sort_order = 0
}

async function saveArea() {
  if (!form.name.trim()) return ElMessage.warning('请输入服务队名称')
  saving.value = true
  try {
    if (editingId.value) {
      await api.put(`/admin/${oc}/areas/${editingId.value}`, form)
    } else {
      await api.post(`/admin/${oc}/areas`, form)
    }
    ElMessage.success('保存成功')
    showAdd.value = false
    resetForm()
    loadAreas()
  } finally { saving.value = false }
}

async function deleteArea(id) {
  try {
    await api.delete(`/admin/${oc}/areas/${id}`)
    ElMessage.success('删除成功')
    loadAreas()
  } catch (e) { /* handled by interceptor */ }
}

async function batchDelete() {
  try {
    await ElMessageBox.confirm(`确认删除选中的 ${selectedIds.value.length} 个服务队？`, '批量删除', { type: 'warning' })
    const res = await api.post(`/admin/${oc}/areas/batch-delete`, { area_ids: selectedIds.value })
    ElMessage.success(res.message)
    selectedIds.value = []
    loadAreas()
  } catch (e) { /* cancelled or handled */ }
}

async function deleteAll() {
  try {
    await ElMessageBox.confirm('确认删除全部服务队？此操作不可恢复！', '删除全部', { type: 'error', confirmButtonText: '确认删除全部' })
    await ElMessageBox.confirm('再次确认：删除后数据无法恢复，是否继续？', '二次确认', { type: 'error' })
    const allIds = areas.value.map(r => r.id)
    const res = await api.post(`/admin/${oc}/areas/batch-delete`, { area_ids: allIds })
    ElMessage.success(res.message)
    selectedIds.value = []
    loadAreas()
  } catch (e) { /* cancelled or error */ }
}

onMounted(loadAreas)
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; margin-bottom: 16px; }
.action-btns { display: flex; gap: 6px; }
.action-btn { border-radius: 8px; font-size:15px; padding: 8px 14px; height: 34px; }
.suggestions { margin-top: 6px; display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.sug-label { font-size:14px; color: #909399; }
.sug-tag { font-size:14px; color: #409eff; background: #ecf5ff; border: 1px solid #d9ecff; border-radius: 4px; padding: 2px 8px; cursor: pointer; transition: all 0.2s; }
.sug-tag:hover { background: #409eff; color: #fff; }
</style>
