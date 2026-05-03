<template>
  <el-card shadow="hover" class="page-card">
    <el-tabs v-model="activeTab" class="import-tabs">
      <!-- ====== Tab 1: 批量导入 ====== -->
      <el-tab-pane label="批量导入" name="import">
        <div class="section-header">
          <h3>批量导入学生</h3>
          <p class="desc">上传Excel文件，一次性导入学生并自动分配到对应小组</p>
        </div>

        <div class="template-section">
          <div class="template-info">
            <el-icon :size="20" color="#409eff"><Document /></el-icon>
            <div>
              <div class="template-title">Excel模板格式</div>
              <div class="template-desc">第一行为表头，从第二行开始填写数据。服务队和小组不存在时会自动创建。</div>
            </div>
            <el-button type="primary" plain size="small" style="margin-left:auto" @click="downloadTemplate">
              <el-icon style="margin-right:4px"><Download /></el-icon>下载模板
            </el-button>
          </div>
          <el-table :data="templateData" border style="margin-top:16px" size="small">
            <el-table-column prop="name" label="姓名" width="80" />
            <el-table-column prop="gender" label="性别" width="60" />
            <el-table-column prop="age" label="年龄" width="60" />
            <el-table-column prop="grade" label="年级" width="80" />
            <el-table-column prop="area" label="服务队" width="120" />
            <el-table-column prop="room" label="小组" width="100" />
          </el-table>
        </div>

        <div class="upload-section">
          <el-upload
            drag
            accept=".xlsx,.xls"
            :show-file-list="false"
            :before-upload="handleUpload"
            :disabled="uploading"
          >
            <el-icon :size="48" color="#c0c4cc"><UploadFilled /></el-icon>
            <div class="upload-text">将Excel文件拖到此处，或 <em>点击上传</em></div>
            <div class="upload-tip">支持 .xlsx / .xls 格式</div>
          </el-upload>
        </div>

        <div v-if="importResult" class="result-section">
          <el-alert :title="importResult.message" type="success" show-icon :closable="false" style="margin-bottom:16px" />
          <div class="result-cards">
            <div class="result-card" style="border-color:#67c23a">
              <div class="result-value" style="color:#67c23a">{{ importResult.imported }}</div>
              <div class="result-label">新增学生</div>
            </div>
            <div class="result-card" style="border-color:#e6a23c">
              <div class="result-value" style="color:#e6a23c">{{ importResult.skipped }}</div>
              <div class="result-label">跳过（重复/缺数据）</div>
            </div>
          </div>
          <div v-if="importResult.errors && importResult.errors.length > 0" style="margin-top:16px">
            <el-alert title="部分数据有问题" type="warning" :closable="false" style="margin-bottom:8px" />
            <div v-for="(err, i) in importResult.errors" :key="i" class="error-item">{{ err }}</div>
          </div>
        </div>
      </el-tab-pane>

      <!-- ====== Tab 2: 分组管理 ====== -->
      <el-tab-pane label="分组管理" name="group">
        <div class="section-header">
          <h3>学生分组管理</h3>
          <p class="desc">查看各小组学生，选择学生后可批量调整到其他小组</p>
        </div>

        <div class="group-toolbar">
          <el-button type="primary" :disabled="selectedStudents.length === 0" @click="showTransferDialog = true">
            <el-icon><Sort /></el-icon>调组 ({{ selectedStudents.length }})
          </el-button>
          <el-button @click="loadGrouped" :loading="loadingGrouped">
            <el-icon><Refresh /></el-icon>刷新
          </el-button>
        </div>

        <div v-loading="loadingGrouped" class="group-content">
          <div v-if="groupedData.length === 0 && !loadingGrouped" class="empty-state">
            <el-icon :size="48" color="#dcdfe6"><Folder /></el-icon>
            <p>暂无学生数据，请先通过「批量导入」添加学生</p>
          </div>

          <div v-for="area in groupedData" :key="area.area_id" class="area-block">
            <div class="area-title">
              <el-icon><OfficeBuilding /></el-icon>
              {{ area.area_name }}
              <span class="area-count">{{ areaStudentCount(area) }} 名学生</span>
            </div>
            <div class="room-grid">
              <div v-for="room in area.rooms" :key="room.room_id" class="room-card">
                <div class="room-header">
                  <span class="room-name">{{ room.room_name }}</span>
                  <el-tag size="small" type="info">{{ room.students.length }} 人</el-tag>
                </div>
                <div class="student-list">
                  <div
                    v-for="s in room.students" :key="s.id"
                    class="student-item"
                    :class="{ selected: isSelected(s.id) }"
                    @click="toggleSelect(s)"
                  >
                    <el-checkbox :model-value="isSelected(s.id)" @click.stop @change="toggleSelect(s)" size="small" />
                    <span class="student-name">{{ s.name }}</span>
                    <span class="student-info">{{ s.gender || '' }} {{ s.grade || '' }}</span>
                  </div>
                  <div v-if="room.students.length === 0" class="room-empty">暂无学生</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 调组弹窗 -->
        <el-dialog v-model="showTransferDialog" title="学生调组" width="450px">
          <el-form label-width="80px">
            <el-form-item label="选中学生">
              <span style="font-size:15px;font-weight:600;color:#409eff">{{ selectedStudents.length }} 名</span>
            </el-form-item>
            <el-form-item label="目标服务队">
              <el-select v-model="transferAreaId" placeholder="选择服务队" clearable style="width:100%" @change="transferRoomId = null">
                <el-option v-for="a in allAreas" :key="a.area_id" :label="a.area_name" :value="a.area_id" />
              </el-select>
            </el-form-item>
            <el-form-item label="目标小组">
              <el-select v-model="transferRoomId" placeholder="选择小组" style="width:100%" :disabled="!transferAreaId">
                <el-option v-for="r in transferRoomOptions" :key="r.room_id" :label="r.room_name" :value="r.room_id" />
              </el-select>
            </el-form-item>
          </el-form>
          <template #footer>
            <el-button @click="showTransferDialog = false">取消</el-button>
            <el-button type="primary" :loading="transferring" @click="submitTransfer">确认调组</el-button>
          </template>
        </el-dialog>
      </el-tab-pane>
    </el-tabs>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const userStore = useUserStore()
const oc = userStore.orgCode
const activeTab = ref('import')

// ===== 导入 =====
const uploading = ref(false)
const importResult = ref(null)

const templateData = [
  { name: '张小明', gender: '男', age: 10, grade: '四年级', area: '东城服务队', room: '阳光组' },
  { name: '李小红', gender: '女', age: 9,  grade: '三年级', area: '东城服务队', room: '阳光组' },
  { name: '王大力', gender: '男', age: 12, grade: '六年级', area: '东城服务队', room: '星火组' },
  { name: '陈小美', gender: '女', age: 8,  grade: '二年级', area: '西城服务队', room: '暖心组' },
]

function downloadTemplate() {
  const header = ['姓名', '性别', '年龄', '年级', '服务队', '小组']
  const rows = templateData.map(r => [r.name, r.gender, r.age, r.grade, r.area, r.room])
  let csv = '\uFEFF'
  csv += header.join(',') + '\n'
  rows.forEach(r => {
    csv += r.map(c => '"' + (c || '') + '"').join(',') + '\n'
  })
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = '星护_学生导入模板.csv'
  a.click()
  URL.revokeObjectURL(url)
}

async function handleUpload(file) {
  uploading.value = true
  importResult.value = null
  const fd = new FormData()
  fd.append('file', file)
  try {
    importResult.value = await api.post(`/admin/${oc}/assets/batch-import`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    ElMessage.success(importResult.value.message)
    // 导入成功后刷新分组数据
    loadGrouped()
  } catch (e) { /* handled by interceptor */ }
  uploading.value = false
  return false
}

// ===== 分组管理 =====
const groupedData = ref([])
const loadingGrouped = ref(false)
const selectedStudents = ref([])   // [{id, name, room_id}]

const showTransferDialog = ref(false)
const transferring = ref(false)
const transferAreaId = ref(null)
const transferRoomId = ref(null)

const allAreas = computed(() => groupedData.value.filter(a => a.area_id !== 0))

const transferRoomOptions = computed(() => {
  if (!transferAreaId.value) return []
  const area = groupedData.value.find(a => a.area_id === transferAreaId.value)
  return area ? area.rooms : []
})

function areaStudentCount(area) {
  return area.rooms.reduce((sum, r) => sum + r.students.length, 0)
}

function isSelected(id) {
  return selectedStudents.value.some(s => s.id === id)
}

function toggleSelect(student) {
  const idx = selectedStudents.value.findIndex(s => s.id === student.id)
  if (idx >= 0) {
    selectedStudents.value.splice(idx, 1)
  } else {
    selectedStudents.value.push({ id: student.id, name: student.name })
  }
}

async function loadGrouped() {
  loadingGrouped.value = true
  try {
    groupedData.value = await api.get(`/admin/${oc}/assets/grouped`)
  } finally {
    loadingGrouped.value = false
  }
}

async function submitTransfer() {
  if (!transferRoomId.value) return ElMessage.warning('请选择目标小组')
  transferring.value = true
  try {
    const res = await api.put(`/admin/${oc}/assets/transfer-room`, {
      asset_ids: selectedStudents.value.map(s => s.id),
      target_room_id: transferRoomId.value,
    })
    ElMessage.success(res.message)
    showTransferDialog.value = false
    selectedStudents.value = []
    transferAreaId.value = null
    transferRoomId.value = null
    loadGrouped()
  } catch (e) {
    ElMessage.error('调组失败')
  } finally {
    transferring.value = false
  }
}

// 切换到分组 tab 时自动加载
watch(activeTab, (v) => {
  if (v === 'group' && groupedData.value.length === 0) loadGrouped()
})

onMounted(() => {})
</script>

<style scoped>
.page-card { border-radius: 12px; }
.import-tabs :deep(.el-tabs__item) { font-size: 15px; font-weight: 600; }

.section-header h3 { font-size: 18px; color: #303133; margin-bottom: 4px; }
.desc { font-size: 14px; color: #909399; }

/* ===== 导入 Tab ===== */
.template-section { margin-top: 24px; padding: 20px; background: #f7f6f3; border-radius: 12px; }
.template-info { display: flex; align-items: center; gap: 10px; }
.template-title { font-weight: 600; color: #303133; }
.template-desc { font-size:15px; color: #909399; }
.upload-section { margin-top: 24px; }
.upload-text { margin-top: 12px; font-size: 15px; color: #606266; }
.upload-text em { color: #409eff; font-style: normal; }
.upload-tip { font-size:14px; color: #c0c4cc; margin-top: 4px; }
.result-section { margin-top: 24px; }
.result-cards { display: flex; gap: 16px; }
.result-card { flex: 1; text-align: center; padding: 20px; border: 2px solid; border-radius: 12px; background: #fdfcfa; }
.result-value { font-size: 32px; font-weight: 700; }
.result-label { font-size:15px; color: #909399; margin-top: 4px; }
.error-item { font-size:15px; color: #e6a23c; padding: 4px 0; }

/* ===== 分组 Tab ===== */
.group-toolbar { display: flex; gap: 8px; margin-bottom: 16px; }
.group-content { min-height: 200px; }
.empty-state { text-align: center; padding: 60px 0; color: #909399; }
.empty-state p { margin-top: 12px; font-size: 14px; }

.area-block { margin-bottom: 24px; }
.area-title {
  display: flex; align-items: center; gap: 6px;
  font-size: 16px; font-weight: 600; color: #303133;
  padding-bottom: 10px; border-bottom: 2px solid #e4e7ed; margin-bottom: 12px;
}
.area-count { font-size:15px; font-weight: 400; color: #909399; margin-left: 8px; }

.room-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.room-card {
  background: #fdfcfa; border: 1px solid #ebeef5; border-radius: 10px;
  overflow: hidden; transition: box-shadow 0.2s;
}
.room-card:hover { box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
.room-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 14px; background: #f5f7fa; border-bottom: 1px solid #ebeef5;
}
.room-name { font-weight: 600; font-size: 14px; color: #303133; }
.student-list { padding: 8px 10px; max-height: 300px; overflow-y: auto; }
.student-item {
  display: flex; align-items: center; gap: 8px;
  padding: 6px 8px; border-radius: 6px; cursor: pointer; transition: background 0.15s;
}
.student-item:hover { background: #f0f2f5; }
.student-item.selected { background: #ecf5ff; }
.student-name { font-size: 14px; color: #303133; flex-shrink: 0; }
.student-info { font-size:14px; color: #909399; margin-left: auto; }
.room-empty { font-size:15px; color: #c0c4cc; text-align: center; padding: 16px 0; }
</style>
