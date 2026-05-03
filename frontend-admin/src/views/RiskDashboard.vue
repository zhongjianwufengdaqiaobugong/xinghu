<template>
  <div class="risk-dashboard">
    <!-- 风险等级统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="4" v-for="card in levelCards" :key="card.key">
        <el-card shadow="hover" class="level-card" :style="{ borderTop: `3px solid ${card.color}` }">
          <div class="level-icon" :style="{ background: card.color + '15', color: card.color }">
            <el-icon :size="24"><component :is="card.icon" /></el-icon>
          </div>
          <div class="level-info">
            <div class="level-value">{{ card.value }}</div>
            <div class="level-label">{{ card.label }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 高风险学生列表 -->
    <el-card shadow="hover" class="risk-table-card">
      <template #header>
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="font-weight:600;font-size:16px">高风险学生预警列表</span>
          <div style="display:flex;gap:12px;align-items:center">
            <el-select v-model="filterArea" placeholder="筛选服务队" clearable style="width:160px" @change="loadDashboard">
              <el-option v-for="a in areas" :key="a.id" :label="a.name" :value="a.id" />
            </el-select>
            <el-button type="primary" plain @click="loadDashboard">
              <el-icon><Refresh /></el-icon>刷新
            </el-button>
          </div>
        </div>
      </template>
      <el-table :data="highRiskStudents" stripe v-loading="loading"
        :row-class-name="rowClassName" empty-text="暂无高风险学生">
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="name" label="学生姓名" min-width="100">
          <template #default="{ row }">
            <span style="font-weight:600;color:#303133">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="area_name" label="服务队" width="100" />
        <el-table-column prop="room_name" label="小组" width="80" />
        <el-table-column label="风险等级" width="100">
          <template #default="{ row }">
            <el-tag :type="levelType(row.risk_level)" size="small" effect="dark" round>
              {{ levelText(row.risk_level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="composite_score" label="综合安全分" width="110">
          <template #default="{ row }">
            <span :style="{ color: row.composite_score >= 70 ? '#67c23a' : row.composite_score >= 40 ? '#e6a23c' : '#f56c6c', fontWeight: 600 }">
              {{ row.composite_score ?? '-' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="assessment_count" label="评估次数" width="90" />
        <el-table-column label="最近评估" width="120">
          <template #default="{ row }">
            <span style="font-size:14px;color:#909399">{{ formatDate(row.last_assessed_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <el-button type="primary" link @click="viewArchive(row)">成长档案</el-button>
            <el-button type="warning" link @click="openAdjust(row)">调整等级</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 趋势预警学生 -->
    <el-card shadow="hover" class="risk-table-card" style="margin-top:20px" v-if="warningStudents.length > 0">
      <template #header>
        <div style="display:flex;align-items:center;gap:8px">
          <el-icon color="#e6a23c" :size="18"><WarningFilled /></el-icon>
          <span style="font-weight:600;font-size:16px">趋势预警（维度连续恶化）</span>
          <el-tag type="warning" size="small" round>{{ warningStudents.length }} 人</el-tag>
        </div>
      </template>
      <el-table :data="warningStudents" stripe empty-text="暂无预警">
        <el-table-column type="index" label="#" width="50" />
        <el-table-column prop="name" label="学生姓名" min-width="100">
          <template #default="{ row }">
            <span style="font-weight:600;color:#303133">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="area_name" label="服务队" width="100" />
        <el-table-column prop="room_name" label="小组" width="80" />
        <el-table-column label="当前等级" width="100">
          <template #default="{ row }">
            <el-tag :type="levelType(row.risk_level)" size="small" effect="dark" round>{{ levelText(row.risk_level) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="恶化维度" min-width="180">
          <template #default="{ row }">
            <el-tag v-for="w in row.warning_dimensions" :key="w" type="danger" size="small" round style="margin-right:4px">{{ dimName(w) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最近评估" width="120">
          <template #default="{ row }">
            <span style="font-size:14px;color:#909399">{{ formatDate(row.last_assessed_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button type="primary" link @click="viewArchive(row)">成长档案</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 调整风险等级弹窗 -->
    <el-dialog v-model="showAdjustDialog" title="手动调整风险等级" width="420px" :close-on-click-modal="false">
      <el-form :model="adjustForm" label-width="80px">
        <el-form-item label="学生">
          <span style="font-weight:600">{{ adjustForm.name }}</span>
        </el-form-item>
        <el-form-item label="当前等级">
          <el-tag :type="levelType(adjustForm.oldLevel)" effect="dark" round>
            {{ levelText(adjustForm.oldLevel) }}
          </el-tag>
        </el-form-item>
        <el-form-item label="调整为">
          <el-radio-group v-model="adjustForm.new_level">
            <el-radio value="low">低风险</el-radio>
            <el-radio value="medium">中风险</el-radio>
            <el-radio value="high">高风险</el-radio>
            <el-radio value="critical">极高</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="调整理由">
          <el-input v-model="adjustForm.reason" type="textarea" :rows="3" placeholder="请说明调整理由" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdjustDialog = false">取消</el-button>
        <el-button type="primary" :loading="adjusting" @click="submitAdjust">确认调整</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const router = useRouter()
const userStore = useUserStore()
const oc = userStore.orgCode

const loading = ref(false)
const dashboard = ref({})
const areas = ref([])
const filterArea = ref(null)

const highRiskStudents = computed(() => dashboard.value.high_risk_students || [])
const warningStudents = computed(() => dashboard.value.warning_students || [])

const levelCards = computed(() => [
  { key: 'low', label: '低风险', value: dashboard.value.low_count || 0, color: '#67c23a', icon: 'CircleCheckFilled' },
  { key: 'medium', label: '中风险', value: dashboard.value.medium_count || 0, color: '#e6a23c', icon: 'WarningFilled' },
  { key: 'high', label: '高风险', value: dashboard.value.high_count || 0, color: '#f56c6c', icon: 'Warning' },
  { key: 'critical', label: '极高风险', value: dashboard.value.critical_count || 0, color: '#c62828', icon: 'CircleCloseFilled' },
  { key: 'unknown', label: '未评估', value: dashboard.value.unknown_count || 0, color: '#909399', icon: 'QuestionFilled' },
])

function levelType(level) {
  return { low: 'success', medium: 'warning', high: 'danger', critical: 'danger' }[level] || 'info'
}

function levelText(level) {
  return { low: '低风险', medium: '中风险', high: '高风险', critical: '极高' }[level] || '未知'
}

const dimNameMap = {
  family_env: '家庭环境', academic: '学业困难', behavior: '行为问题',
  mental_health: '心理健康', peer: '同伴关系', economic: '经济状况',
  social_support: '社会支持', self_efficacy: '自我效能', parent_child: '亲子关系',
  school_adapt: '学校适应', emotion_reg: '情绪调节', community: '社区资源',
}
function dimName(code) { return dimNameMap[code] || code }

function formatDate(iso) {
  if (!iso) return '-'
  return iso.slice(0, 10)
}

function rowClassName({ row }) {
  return row.risk_level === 'critical' ? 'critical-row' : ''
}

async function loadDashboard() {
  loading.value = true
  try {
    const params = {}
    if (filterArea.value) params.area_id = filterArea.value
    dashboard.value = await api.get(`/assessment/${oc}/risk-dashboard`, { params })
  } finally { loading.value = false }
}

async function loadAreas() {
  areas.value = await api.get(`/admin/${oc}/areas`)
}

function viewArchive(row) {
  router.push(`/growth-archive/${row.asset_id}`)
}

// 调整等级
const showAdjustDialog = ref(false)
const adjusting = ref(false)
const adjustForm = reactive({ asset_id: null, name: '', oldLevel: '', new_level: 'medium', reason: '' })

function openAdjust(row) {
  adjustForm.asset_id = row.asset_id
  adjustForm.name = row.name
  adjustForm.oldLevel = row.risk_level
  adjustForm.new_level = row.risk_level
  adjustForm.reason = ''
  showAdjustDialog.value = true
}

async function submitAdjust() {
  if (!adjustForm.reason) return ElMessage.warning('请填写调整理由')
  if (adjustForm.new_level === adjustForm.oldLevel) return ElMessage.warning('新等级与当前等级相同')
  adjusting.value = true
  try {
    await api.put(`/assessment/${oc}/students/${adjustForm.asset_id}/risk-level`, {
      new_level: adjustForm.new_level,
      reason: adjustForm.reason,
    })
    ElMessage.success('调整成功')
    showAdjustDialog.value = false
    loadDashboard()
  } finally { adjusting.value = false }
}

onMounted(() => { loadDashboard(); loadAreas() })
</script>

<style scoped>
.stat-row { margin-bottom: 20px; }
.level-card { border-radius: 12px; }
.level-card :deep(.el-card__body) { display: flex; align-items: center; gap: 14px; padding: 18px; }
.level-icon { width: 50px; height: 50px; border-radius: 12px; display: flex; align-items: center; justify-content: center; }
.level-value { font-size: 26px; font-weight: 700; color: #303133; line-height: 1.2; }
.level-label { font-size:15px; color: #909399; margin-top: 2px; }
.risk-table-card { border-radius: 12px; }
:deep(.critical-row) { background-color: #fef0f0 !important; }
</style>
