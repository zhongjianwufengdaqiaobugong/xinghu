<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <span class="section-title">预设及自定义学生类别</span>
      <div style="display:flex;gap:8px">
        <el-button @click="toggleExpand">{{ allExpanded ? '全部收起' : '全部展开' }}</el-button>
        <el-popconfirm title="确认重置？将删除旧类别并创建默认学生类别（小学生/初中生/高中生）" @confirm="resetCategories">
          <template #reference>
            <el-button type="warning"><el-icon><RefreshRight /></el-icon>重置默认类别</el-button>
          </template>
        </el-popconfirm>
        <el-button type="primary" @click="openAdd(null)"><el-icon><Plus /></el-icon>新增一级类别</el-button>
      </div>
    </div>
    <el-table ref="tableRef" :data="categories" stripe v-loading="loading" row-key="id" :tree-props="{ children: 'children' }" :default-expand-all="false" style="width:100%">
      <el-table-column prop="name" label="类别名称" min-width="280" />
      <el-table-column prop="code_prefix" label="编号前缀" min-width="120" align="center" />
      <el-table-column label="类型" min-width="100" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.parent_id" type="" size="small">子类别</el-tag>
          <el-tag v-else :type="row.is_predefined ? 'info' : 'warning'" size="small">{{ row.is_predefined ? '预设' : '自定义' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" min-width="140" align="center">
        <template #default="{ row }">
          <el-button v-if="!row.parent_id" type="primary" link size="small" @click="openAdd(row)">添加子类别</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showAdd" :title="addParent ? `为「${addParent.name}」添加子类别` : '新增一级类别'" width="420px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="类别名称"><el-input v-model="form.name" :placeholder="addParent ? '如：一年级' : '如：小学生'" /></el-form-item>
        <el-form-item label="编号前缀"><el-input v-model="form.code_prefix" :placeholder="addParent ? `如：${addParent.code_prefix}01` : '如：XX'" maxlength="6" />
          <div style="font-size:14px;color:#909399;margin-top:4px">大写字母/数字，将用于学生编号</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveCat">保存</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const userStore = useUserStore()
const oc = userStore.orgCode
const categories = ref([])
const loading = ref(false)
const saving = ref(false)
const showAdd = ref(false)
const addParent = ref(null)
const form = reactive({ name: '', code_prefix: '', parent_id: null })
const tableRef = ref(null)
const allExpanded = ref(false)

function toggleExpand() {
  const table = tableRef.value
  if (!table) return
  allExpanded.value = !allExpanded.value
  categories.value.forEach(row => {
    if (row.children && row.children.length) {
      table.toggleRowExpansion(row, allExpanded.value)
    }
  })
}

function openAdd(parent) {
  addParent.value = parent
  form.name = ''
  form.code_prefix = parent ? parent.code_prefix : ''
  form.parent_id = parent ? parent.id : null
  showAdd.value = true
}

async function loadCategories() {
  loading.value = true
  try { categories.value = await api.get(`/admin/${oc}/categories`) } finally { loading.value = false }
}

async function resetCategories() {
  try {
    const res = await api.post(`/admin/${oc}/categories/reset`)
    ElMessage.success(res.message || '重置成功')
    loadCategories()
  } catch (e) {
    ElMessage.error('重置失败')
  }
}

async function saveCat() {
  if (!form.name.trim() || !form.code_prefix.trim()) return ElMessage.warning('请填写完整')
  saving.value = true
  try {
    await api.post(`/admin/${oc}/categories`, {
      name: form.name,
      code_prefix: form.code_prefix.toUpperCase(),
      parent_id: form.parent_id
    })
    ElMessage.success('添加成功'); showAdd.value = false; loadCategories()
  } finally { saving.value = false }
}

onMounted(loadCategories)
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.section-title { font-size: 15px; font-weight: 600; color: #303133; }
</style>
