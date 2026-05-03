<template>
  <div class="batch-import-page">
    <!-- ========== 上栏：狮友导入 ========== -->
    <el-card shadow="hover" class="section-card">
      <div class="section-badge lion-badge">
        <el-icon><UserFilled /></el-icon> 狮友导入
      </div>
      <div class="page-header">
        <h3>批量导入服务队、小组和狮友</h3>
        <p class="desc">上传Excel文件，一次性完成服务队、小组、狮友的创建</p>
      </div>

      <div class="import-row">
        <div class="template-section">
          <div class="template-info">
            <el-icon :size="20" color="#409eff"><Document /></el-icon>
            <div>
              <div class="template-title">Excel模板格式</div>
              <div class="template-desc">第一行为表头，从第二行开始填写数据</div>
            </div>
            <el-button type="primary" plain size="small" style="margin-left:auto" @click="downloadLionTemplate">
              <el-icon style="margin-right:4px"><Download /></el-icon>下载模板
            </el-button>
          </div>
          <el-table :data="lionTemplateData" border style="margin-top:16px;width:auto" size="small">
            <el-table-column prop="area" label="服务队" width="120" />
            <el-table-column prop="room_name" label="小组名" width="140" />
            <el-table-column prop="employee" label="狮友" width="100" />
          </el-table>
        </div>

        <div class="upload-section">
          <el-upload drag accept=".xlsx,.xls,.csv" :show-file-list="false" :before-upload="handleLionUpload" :disabled="lionUploading">
            <el-icon :size="32" color="#c0c4cc"><UploadFilled /></el-icon>
            <div class="upload-text">拖入文件 或 <em>点击上传</em></div>
            <div class="upload-tip">.xlsx / .xls / .csv</div>
          </el-upload>
        </div>
      </div>

      <div v-if="lionResult" class="result-section">
        <el-alert :title="lionResult.message" type="success" show-icon :closable="false" style="margin-bottom:16px" />
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="result-card" style="border-color:#409eff">
              <div class="result-value" style="color:#409eff">{{ lionResult.area_count }}</div>
              <div class="result-label">新增服务队</div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="result-card" style="border-color:#e6a23c">
              <div class="result-value" style="color:#e6a23c">{{ lionResult.room_count }}</div>
              <div class="result-label">新增小组</div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="result-card" style="border-color:#67c23a">
              <div class="result-value" style="color:#67c23a">{{ lionResult.emp_count }}</div>
              <div class="result-label">新增狮友</div>
            </div>
          </el-col>
        </el-row>
        <div v-if="lionResult.errors && lionResult.errors.length > 0" style="margin-top:16px">
          <el-alert title="部分数据有问题" type="warning" :closable="false" style="margin-bottom:8px" />
          <div v-for="(err, i) in lionResult.errors" :key="i" class="error-item">{{ err }}</div>
        </div>
      </div>
    </el-card>

    <!-- ========== 分隔符 ========== -->
    <div class="section-divider">
      <el-divider>
        <el-icon :size="18"><Bottom /></el-icon>
      </el-divider>
    </div>

    <!-- ========== 下栏：学生导入与分组 ========== -->
    <el-card shadow="hover" class="section-card">
      <div class="section-badge student-badge">
        <el-icon><User /></el-icon> 学生导入与分组
      </div>

      <el-tabs v-model="studentTab" class="student-tabs">
        <!-- Tab 1: 学生批量导入 -->
        <el-tab-pane label="批量导入" name="import">
          <div class="section-header">
            <h3>批量导入学生</h3>
            <p class="desc">上传Excel文件，一次性导入学生并自动分配到对应小组。同名+同组的学生会自动跳过，不会产生重复记录。</p>
          </div>

          <div class="import-row">
            <div class="template-section">
              <div class="template-info">
                <el-icon :size="20" color="#67c23a"><Document /></el-icon>
                <div>
                  <div class="template-title">Excel模板格式</div>
                  <div class="template-desc">必填：姓名、服务队、小组。其余字段选填，可后续在学生档案中补充。</div>
                </div>
                <el-button type="success" plain size="small" style="margin-left:auto" @click="downloadStudentTemplate">
                  <el-icon style="margin-right:4px"><Download /></el-icon>下载模板
                </el-button>
              </div>
              <el-table :data="studentTemplateData" border style="margin-top:16px;width:auto" size="small">
                <el-table-column prop="name" label="姓名" width="70" />
                <el-table-column prop="gender" label="性别" width="50" />
                <el-table-column prop="birth_date" label="出生日期" width="95" />
                <el-table-column prop="grade" label="年级" width="70" />
                <el-table-column prop="school_name" label="学校" width="100" />
                <el-table-column prop="residence" label="居住地" width="90" />
                <el-table-column prop="contact_info" label="联系人" width="100" />
                <el-table-column prop="family_members" label="家庭成员" width="100" />
                <el-table-column prop="area" label="服务队" width="100" />
                <el-table-column prop="room" label="小组" width="80" />
              </el-table>
            </div>

            <div class="upload-section">
              <el-upload drag accept=".xlsx,.xls,.csv" :show-file-list="false" :before-upload="handleStudentUpload" :disabled="studentUploading">
                <el-icon :size="32" color="#c0c4cc"><UploadFilled /></el-icon>
                <div class="upload-text">拖入文件 或 <em>点击上传</em></div>
                <div class="upload-tip">.xlsx / .xls</div>
              </el-upload>
            </div>
          </div>

          <div v-if="studentResult" class="result-section">
            <el-alert :title="studentResult.message" type="success" show-icon :closable="false" style="margin-bottom:16px" />
            <div class="result-cards">
              <div class="result-card" style="border-color:#67c23a">
                <div class="result-value" style="color:#67c23a">{{ studentResult.imported }}</div>
                <div class="result-label">新增学生</div>
              </div>
              <div class="result-card" style="border-color:#e6a23c">
                <div class="result-value" style="color:#e6a23c">{{ studentResult.skipped }}</div>
                <div class="result-label">跳过（重复/缺数据）</div>
              </div>
            </div>
            <div v-if="studentResult.errors && studentResult.errors.length > 0" style="margin-top:16px">
              <el-alert title="部分数据有问题" type="warning" :closable="false" style="margin-bottom:8px" />
              <div v-for="(err, i) in studentResult.errors" :key="i" class="error-item">{{ err }}</div>
            </div>
          </div>
        </el-tab-pane>

        <!-- Tab 2: 学生分组管理 -->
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
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const userStore = useUserStore()
const oc = userStore.orgCode

// ===== 狮友导入 =====
const lionUploading = ref(false)
const lionResult = ref(null)

const lionTemplateData = [
  { area: '东城服务队', room_number: '1', room_name: '阳光组', employee: '陈志远' },
  { area: '东城服务队', room_number: '1', room_name: '阳光组', employee: '林书瑶' },
  { area: '东城服务队', room_number: '2', room_name: '星火组', employee: '顾明哲' },
  { area: '西城服务队', room_number: '1', room_name: '暖心组', employee: '沈悦晨' },
]

function downloadLionTemplate() {
  const header = ['服务队', '编号', '小组', '狮友']
  const rows = lionTemplateData.map(r => [r.area, r.room_number, r.room_name, r.employee])
  let csv = '\uFEFF'
  csv += header.join(',') + '\n'
  rows.forEach(r => { csv += r.map(c => '"' + (c || '') + '"').join(',') + '\n' })
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = '星护_狮友导入模板.csv'; a.click()
  URL.revokeObjectURL(url)
}

async function handleLionUpload(file) {
  lionUploading.value = true; lionResult.value = null
  const fd = new FormData(); fd.append('file', file)
  try {
    lionResult.value = await api.post(`/admin/${oc}/batch-import`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    ElMessage.success(lionResult.value.message)
  } catch (e) { /* handled */ }
  lionUploading.value = false
  return false
}

// ===== 学生导入 =====
const studentTab = ref('import')
const studentUploading = ref(false)
const studentResult = ref(null)

const studentTemplateData = [
  { name: '张小明', gender: '男', birth_date: '2014-05-12', grade: '四年级', school_name: '阳光小学', residence: '东城区XX路', contact_info: '张父 13800000001', family_members: '父母+弟弟', area: '东城服务队', room: '阳光组' },
  { name: '李小红', gender: '女', birth_date: '2015-09-03', grade: '三年级', school_name: '阳光小学', residence: '东城区YY路', contact_info: '李母 13900000002', family_members: '母亲+祖母', area: '东城服务队', room: '阳光组' },
  { name: '王大力', gender: '男', birth_date: '2012-01-20', grade: '六年级', school_name: '星火中学', residence: '西城区ZZ路', contact_info: '王叔 13700000003', family_members: '叔叔+婶婶', area: '西城服务队', room: '暖心组' },
]

function downloadStudentTemplate() {
  const header = ['姓名', '性别', '出生日期', '年级', '学校名称', '居住地', '联系人信息', '家庭成员构成', '身高', '是否在读', '性格特征', '兴趣爱好', '首次资助时间', '资助年限', '资助状态', '服务队', '小组']
  const rows = [
    ['张小明', '男', '2014-05-12', '四年级', '阳光小学', '东城区XX路', '张父 13800000001', '父母+弟弟', '135', '是', '开朗', '足球', '', '', '', '东城服务队', '阳光组'],
    ['李小红', '女', '2015-09-03', '三年级', '阳光小学', '东城区YY路', '李母 13900000002', '母亲+祖母', '', '是', '', '画画', '', '', '', '东城服务队', '阳光组'],
    ['王大力', '男', '2012-01-20', '六年级', '星火中学', '西城区ZZ路', '王叔 13700000003', '叔叔+婶婶', '150', '是', '内向', '', '', '', '', '西城服务队', '暖心组'],
  ]
  let csv = '\uFEFF'
  csv += header.join(',') + '\n'
  rows.forEach(r => { csv += r.map(c => '"' + (c || '') + '"').join(',') + '\n' })
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = '星护_学生导入模板.csv'; a.click()
  URL.revokeObjectURL(url)
}

async function handleStudentUpload(file) {
  studentUploading.value = true; studentResult.value = null
  const fd = new FormData(); fd.append('file', file)
  try {
    studentResult.value = await api.post(`/admin/${oc}/assets/batch-import`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    ElMessage.success(studentResult.value.message)
    loadGrouped()
  } catch (e) { /* handled */ }
  studentUploading.value = false
  return false
}

// ===== 分组管理 =====
const groupedData = ref([])
const loadingGrouped = ref(false)
const selectedStudents = ref([])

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

function areaStudentCount(area) { return area.rooms.reduce((sum, r) => sum + r.students.length, 0) }
function isSelected(id) { return selectedStudents.value.some(s => s.id === id) }

function toggleSelect(student) {
  const idx = selectedStudents.value.findIndex(s => s.id === student.id)
  if (idx >= 0) selectedStudents.value.splice(idx, 1)
  else selectedStudents.value.push({ id: student.id, name: student.name })
}

async function loadGrouped() {
  loadingGrouped.value = true
  try { groupedData.value = await api.get(`/admin/${oc}/assets/grouped`) }
  finally { loadingGrouped.value = false }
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
    transferAreaId.value = null; transferRoomId.value = null
    loadGrouped()
  } catch (e) { ElMessage.error('调组失败') }
  finally { transferring.value = false }
}

watch(studentTab, (v) => {
  if (v === 'group' && groupedData.value.length === 0) loadGrouped()
})
</script>

<style scoped>
.batch-import-page { display: flex; flex-direction: column; gap: 0; }
.section-card { border-radius: 12px; position: relative; }
.section-badge {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 15px; font-weight: 700; padding: 6px 16px;
  border-radius: 8px; margin-bottom: 16px;
}
.lion-badge { background: #ecf5ff; color: #409eff; }
.student-badge { background: #f0f9eb; color: #67c23a; }

.section-divider { padding: 8px 0; }
.section-divider :deep(.el-divider__text) { background: #f3f2ef; color: #c0c4cc; }

.page-header h3, .section-header h3 { font-size: 18px; color: #303133; margin-bottom: 4px; }
.desc { font-size: 14px; color: #909399; }
.student-tabs :deep(.el-tabs__item) { font-size: 15px; font-weight: 600; }

/* 模板 & 上传：用 grid 确保无空白 */
.import-row { display: grid; grid-template-columns: auto 1fr; gap: 20px; margin-top: 20px; }
.template-section { padding: 20px; background: #f7f6f3; border-radius: 12px; overflow: auto; }
.template-section :deep(.el-table) { width: auto !important; }
.template-info { display: flex; align-items: center; gap: 10px; }
.template-title { font-weight: 600; color: #303133; }
.template-desc { font-size:15px; color: #909399; }
.upload-section { display: block; }
.upload-section :deep(.el-upload) { display: block !important; width: 100% !important; height: 100%; }
.upload-section :deep(.el-upload-dragger) { width: 100% !important; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 24px; min-height: 180px; box-sizing: border-box; }
.upload-text { margin-top: 8px; font-size: 15px; color: #606266; text-align: center; }
.upload-text em { color: #409eff; font-style: normal; }
.upload-tip { font-size:14px; color: #c0c4cc; margin-top: 4px; }

/* 结果 */
.result-section { margin-top: 20px; }
.result-cards { display: flex; gap: 16px; }
.result-card { flex: 1; text-align: center; padding: 20px; border: 2px solid; border-radius: 12px; background: #fdfcfa; }
.result-value { font-size: 32px; font-weight: 700; }
.result-label { font-size:15px; color: #909399; margin-top: 4px; }
.error-item { font-size:15px; color: #e6a23c; padding: 4px 0; }

/* 分组管理 */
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
