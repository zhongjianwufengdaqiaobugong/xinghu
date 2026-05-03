<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <el-select v-model="filterStatus" placeholder="审核状态" clearable style="width:120px" @change="loadAssets">
          <el-option label="待审核" value="pending" />
          <el-option label="已审核" value="approved" />
          <el-option label="已驳回" value="rejected" />
        </el-select>
        <el-button type="info" plain @click="showChangeRecords = true"><el-icon><Document /></el-icon>变更记录</el-button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <el-button type="primary" @click="batchApprove" :disabled="selectedIds.length === 0" v-if="filterStatus==='pending'">
          <el-icon><Check /></el-icon>批量通过 ({{ selectedIds.length }})
        </el-button>
        <el-button type="warning" @click="openChange" :disabled="selectedIds.length === 0" v-if="filterStatus==='approved'">
          <el-icon><Switch /></el-icon>变更 ({{ selectedIds.length }})
        </el-button>
      </div>
    </div>
    <div style="margin-bottom:10px;color:#909399;font-size:15px">共 <b style="color:#303133;font-size:15px">{{ assets.length }}</b> 名学生</div>
    <el-table :data="assets" stripe v-loading="loading" @selection-change="onSelect" style="width:100%">
      <el-table-column type="selection" width="40" v-if="filterStatus==='pending' || filterStatus==='approved' || filterStatus==='rejected'" />
      <el-table-column type="index" label="#" width="45" />
      <el-table-column prop="asset_code" label="编号" min-width="80">
        <template #default="{ row }">{{ row.asset_code || '待编号' }}</template>
      </el-table-column>
      <el-table-column prop="name" label="姓名" min-width="80" />
      <el-table-column label="性别" min-width="50" align="center">
        <template #default="{ row }">
          <span v-if="row.gender">{{ row.gender }}</span>
          <span v-else style="color:#c0c4cc">-</span>
        </template>
      </el-table-column>
      <el-table-column label="年龄" min-width="50" align="center">
        <template #default="{ row }">
          <span v-if="row.age != null">{{ row.age }}</span>
          <span v-else style="color:#c0c4cc">-</span>
        </template>
      </el-table-column>
      <el-table-column label="年级" min-width="60" align="center">
        <template #default="{ row }">
          <span v-if="row.grade">{{ row.grade }}</span>
          <span v-else style="color:#c0c4cc">-</span>
        </template>
      </el-table-column>
      <el-table-column label="近照" min-width="55" align="center">
        <template #default="{ row }">
          <el-image v-if="row.latest_photo" :src="row.latest_photo" :preview-src-list="[row.latest_photo]" :z-index="3000" preview-teleported :initial-index="0" style="width:36px;height:36px;border-radius:50%;cursor:pointer" fit="cover" />
          <el-avatar v-else :size="36" style="background:#f0f2f5;color:#c0c4cc"><el-icon><User /></el-icon></el-avatar>
        </template>
      </el-table-column>
      <el-table-column label="风险" min-width="60" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.risk_level && row.risk_level !== 'unknown'"
            :type="{ low: 'success', medium: 'warning', high: 'danger', critical: 'danger' }[row.risk_level] || 'info'"
            size="small" round effect="dark">
            {{ { low: '低', medium: '中', high: '高', critical: '极高' }[row.risk_level] || '-' }}
          </el-tag>
          <span v-else style="color:#c0c4cc;font-size:14px">-</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" min-width="320">
        <template #default="{ row }">
          <div class="action-btns">
            <template v-if="row.status === 'pending' || row.status === 'rejected'">
              <el-button size="small" type="success" @click="approveOne(row.id)">通过</el-button>
              <el-button size="small" type="danger" @click="rejectOne(row.id)">驳回</el-button>
            </template>
            <el-button size="small" type="primary" @click="viewArchive(row)" v-if="row.status === 'approved'">档案</el-button>
            <el-button size="small" style="background:#8b5cf6;border-color:#8b5cf6;color:#fff" @click="startAssessment(row)" v-if="row.status === 'approved'">评估</el-button>
            <el-button size="small" type="warning" @click="openChangeSingle(row)" v-if="row.status === 'approved'">变更</el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <!-- 学生变更弹窗 -->
    <el-dialog v-model="showChangeDialog" title="学生变更" width="450px">
      <el-form label-width="80px">
        <el-form-item label="变更数量">
          <span style="font-size:16px;font-weight:600;color:#e6a23c">{{ changeIds.length }} 名学生</span>
        </el-form-item>
        <el-form-item label="变更类型">
          <el-radio-group v-model="changeForm.disposal_type">
            <el-radio value="scrap">毕业</el-radio>
            <el-radio value="sale">转出</el-radio>
            <el-radio value="transfer">退出</el-radio>
            <el-radio value="donate">其他</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="变更原因">
          <el-input v-model="changeForm.reason" type="textarea" :rows="3" placeholder="请填写变更原因（选填）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showChangeDialog = false">取消</el-button>
        <el-button type="warning" :loading="changing" @click="submitChange">确认变更</el-button>
      </template>
    </el-dialog>

    <!-- 变更记录抽屉 -->
    <el-drawer v-model="showChangeRecords" size="75%" :with-header="false" class="change-drawer">
      <div class="change-page">
        <div class="change-header">
          <div class="change-header-left">
            <div class="change-title-icon"><el-icon :size="22"><Document /></el-icon></div>
            <div>
              <h2 class="change-title">学生变更记录</h2>
              <p class="change-subtitle">共 {{ changeRecords.length }} 条记录</p>
            </div>
          </div>
          <el-button class="change-close-btn" icon="Close" circle @click="showChangeRecords = false" />
        </div>

        <div class="change-stats" v-if="changeRecords.length > 0">
          <div v-for="s in changeStats" :key="s.key" class="change-stat-card" :style="{ '--stat-color': s.color }">
            <div class="stat-card-icon" :style="{ background: s.color + '18', color: s.color }">
              <el-icon :size="20"><component :is="s.icon" /></el-icon>
            </div>
            <div class="stat-card-info">
              <span class="stat-card-value">{{ s.count }}</span>
              <span class="stat-card-label">{{ s.label }}</span>
            </div>
          </div>
        </div>

        <div class="change-table-wrap" v-loading="loadingRecords">
          <el-table v-if="changeRecords.length > 0" :data="changeRecords" class="change-table" :header-cell-style="{ background: '#f3f2ef', color: '#606266', fontWeight: 600, fontSize: '13px' }" :row-style="{ cursor: 'default' }">
            <el-table-column type="index" label="#" width="42" align="center" />
            <el-table-column prop="asset_code" label="编号" width="95">
              <template #default="{ row }">
                <span class="mono-code">{{ row.asset_code }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="asset_name" label="学生名称" min-width="110">
              <template #default="{ row }">
                <span style="font-weight:500;color:#303133">{{ row.asset_name }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="category_name" label="类别" width="80">
              <template #default="{ row }">
                <span style="color:#909399">{{ row.category_name }}</span>
              </template>
            </el-table-column>
            <el-table-column label="位置" width="120">
              <template #default="{ row }">
                <div style="line-height:1.5">
                  <div style="font-size:15px;color:#606266">{{ row.area_name }}</div>
                  <div style="font-size:14px;color:#909399">{{ row.room_name || row.room_number }}</div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="registered_by" label="原负责人" width="80" />
            <el-table-column label="变更类型" width="80" align="center">
              <template #default="{ row }">
                <span class="change-type-badge" :class="'change-type--' + row.disposal_type">
                  {{ row.disposal_type_label }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="reason" label="原因" min-width="100" show-overflow-tooltip>
              <template #default="{ row }">
                <span style="color:#606266">{{ row.reason || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作人/时间" width="140">
              <template #default="{ row }">
                <div style="line-height:1.5">
                  <div style="font-size:15px;color:#303133">{{ row.disposed_by }}</div>
                  <div style="font-size:14px;color:#909399">{{ row.created_at }}</div>
                </div>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="!loadingRecords && changeRecords.length === 0" class="change-empty">
            <el-icon :size="56" color="#dcdfe6"><Switch /></el-icon>
            <p class="change-empty-title">暂无变更记录</p>
            <p class="change-empty-desc">学生变更（毕业、转出、退出等）后会在此显示记录</p>
          </div>
        </div>
      </div>
    </el-drawer>
  </el-card>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const oc = userStore.orgCode
const assets = ref([])
const loading = ref(false)
const filterStatus = ref(null)
const selectedIds = ref([])

// 变更
const showChangeDialog = ref(false)
const changing = ref(false)
const changeIds = ref([])
const changeForm = reactive({ disposal_type: 'scrap', reason: '' })

// 变更记录
const showChangeRecords = ref(false)
const changeRecords = ref([])
const loadingRecords = ref(false)

const changeStats = computed(() => {
  const records = changeRecords.value
  const typeMap = {
    scrap:    { label: '毕业', icon: 'SuccessFilled',     color: '#10b981' },
    sale:     { label: '转出', icon: 'Sort',              color: '#3b82f6' },
    transfer: { label: '退出', icon: 'CircleCloseFilled', color: '#ef4444' },
    donate:   { label: '其他', icon: 'MoreFilled',        color: '#f59e0b' },
  }
  return Object.entries(typeMap).map(([key, meta]) => ({
    key,
    ...meta,
    count: records.filter(r => r.disposal_type === key).length,
  })).filter(s => s.count > 0)
})

async function loadAssets() {
  loading.value = true
  try {
    const params = {}
    if (filterStatus.value) params.status = filterStatus.value
    assets.value = await api.get(`/admin/${oc}/assets`, { params })
  } finally { loading.value = false }
}

function onSelect(rows) { selectedIds.value = rows.map(r => r.id) }

async function approveOne(id) {
  await api.put(`/admin/${oc}/assets/${id}/approve`)
  ElMessage.success('审核通过'); loadAssets()
}

async function rejectOne(id) {
  try {
    const { value: reason } = await ElMessageBox.prompt('请输入驳回原因（选填）', '驳回学生', {
      confirmButtonText: '确认驳回',
      cancelButtonText: '取消',
      inputType: 'textarea',
      inputPlaceholder: '填写驳回原因，方便建档人修正',
    })
    await api.put(`/admin/${oc}/assets/${id}/reject`, { reason: reason || '' })
    ElMessage.success('已驳回'); loadAssets()
  } catch (e) {
    // 用户取消不做处理
  }
}

async function batchApprove() {
  await api.put(`/admin/${oc}/assets/batch-approve`, selectedIds.value)
  ElMessage.success('批量审核完成'); selectedIds.value = []; loadAssets()
}

function openChange() {
  changeIds.value = [...selectedIds.value]
  changeForm.disposal_type = 'scrap'
  changeForm.reason = ''
  showChangeDialog.value = true
}

function openChangeSingle(row) {
  changeIds.value = [row.id]
  changeForm.disposal_type = 'scrap'
  changeForm.reason = ''
  showChangeDialog.value = true
}

const typeLabels = { scrap: '毕业', sale: '转出', transfer: '退出', donate: '其他' }

async function submitChange() {
  const label = typeLabels[changeForm.disposal_type] || '变更'
  try {
    await ElMessageBox.confirm(`确认将 ${changeIds.value.length} 名学生标记为「${label}」？变更后学生将从台账中移除。`, '确认变更', { type: 'warning' })
  } catch { return }

  changing.value = true
  try {
    const res = await api.post(`/admin/${oc}/assets/dispose`, {
      asset_ids: changeIds.value,
      disposal_type: changeForm.disposal_type,
      reason: changeForm.reason,
    })
    ElMessage.success(res.message)
    showChangeDialog.value = false
    selectedIds.value = []
    loadAssets()
  } catch (e) {
    ElMessage.error('变更失败')
  } finally {
    changing.value = false
  }
}

async function loadChangeRecords() {
  loadingRecords.value = true
  try {
    changeRecords.value = await api.get(`/admin/${oc}/assets/disposal-records`)
  } finally { loadingRecords.value = false }
}

watch(showChangeRecords, (v) => { if (v) loadChangeRecords() })

function viewArchive(row) {
  router.push(`/growth-archive/${row.id}`)
}

function startAssessment(row) {
  router.push(`/admin-assessment/${row.id}?name=${encodeURIComponent(row.name)}`)
}

onMounted(() => {
  if (route.query.status) filterStatus.value = route.query.status
  loadAssets()
})
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 16px; flex-wrap: wrap; gap: 8px; }
.action-btns { display: flex; gap: 4px; flex-wrap: wrap; }
.key-traits { font-size:14px; color: #606266; line-height: 1.6; word-break: keep-all; }

/* ======== Change Records Drawer ======== */
.change-page {
  padding: 0 32px 32px;
  background: #f7f6f3;
  min-height: 100vh;
}

.change-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24px 0 20px;
  border-bottom: 1px solid #ebeef5;
  margin-bottom: 20px;
}
.change-header-left {
  display: flex;
  align-items: center;
  gap: 14px;
}
.change-title-icon {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
}
.change-title {
  font-size: 20px;
  font-weight: 700;
  color: #1d2129;
  margin: 0;
  line-height: 1.3;
}
.change-subtitle {
  font-size:15px;
  color: #909399;
  margin: 2px 0 0;
}
.change-close-btn {
  border: none;
  background: #f0f2f5;
  color: #909399;
}
.change-close-btn:hover {
  background: #e8eaed;
  color: #606266;
}

/* Stats Cards */
.change-stats {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
}
.change-stat-card {
  flex: 1;
  background: #fdfcfa;
  border-radius: 12px;
  padding: 18px 20px;
  display: flex;
  align-items: center;
  gap: 14px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.06);
  border: 1px solid #f0f0f0;
  transition: box-shadow 0.2s;
}
.change-stat-card:hover {
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
}
.stat-card-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.stat-card-info {
  display: flex;
  flex-direction: column;
}
.stat-card-value {
  font-size: 24px;
  font-weight: 700;
  color: #1d2129;
  line-height: 1.2;
}
.stat-card-label {
  font-size:15px;
  color: #86909c;
  margin-top: 2px;
}

/* Table */
.change-table-wrap {
  background: #fdfcfa;
  border-radius: 12px;
  padding: 4px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.06);
  border: 1px solid #f0f0f0;
}
.change-table {
  border-radius: 10px;
  overflow: hidden;
}
.mono-code {
  font-family: 'SF Mono', 'Cascadia Code', 'Consolas', monospace;
  font-size:15px;
  color: #667eea;
  background: #667eea12;
  padding: 2px 8px;
  border-radius: 4px;
}

/* Change Type Badge */
.change-type-badge {
  display: inline-block;
  padding: 3px 12px;
  border-radius: 20px;
  font-size:14px;
  font-weight: 600;
  letter-spacing: 0.5px;
}
.change-type--scrap {
  color: #10b981;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
}
.change-type--sale {
  color: #3b82f6;
  background: #eff6ff;
  border: 1px solid #bfdbfe;
}
.change-type--transfer {
  color: #ef4444;
  background: #fef2f2;
  border: 1px solid #fecaca;
}
.change-type--donate {
  color: #f59e0b;
  background: #fffbeb;
  border: 1px solid #fde68a;
}

/* Empty State */
.change-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 0;
}
.change-empty-title {
  font-size: 16px;
  font-weight: 600;
  color: #909399;
  margin: 16px 0 6px;
}
.change-empty-desc {
  font-size:15px;
  color: #c0c4cc;
  margin: 0;
}
</style>
