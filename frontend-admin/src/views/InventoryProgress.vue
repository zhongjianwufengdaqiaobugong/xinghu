<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <el-button @click="$router.back()" text><el-icon><ArrowLeft /></el-icon>返回</el-button>
      <span class="section-title">{{ isRegister ? '建档进度' : '家访进度' }} - {{ progress.task_title }}</span>
      <span></span>
    </div>
    <el-row :gutter="20" style="margin-bottom:20px">
      <template v-if="isRegister">
        <el-col :span="6"><el-statistic title="总小组数" :value="progress.total_rooms" /></el-col>
        <el-col :span="6"><el-statistic title="已完成" :value="progress.completed_rooms" /></el-col>
        <el-col :span="6"><el-statistic title="待完成" :value="progress.pending_rooms" /></el-col>
        <el-col :span="6"><el-statistic title="已建档学生" :value="progress.registered_assets" /></el-col>
      </template>
      <template v-else>
        <el-col :span="6"><el-statistic title="总学生数" :value="progress.total_assets" /></el-col>
        <el-col :span="6"><el-statistic title="已确认" :value="progress.confirmed_count" /></el-col>
        <el-col :span="6"><el-statistic title="不在家" :value="progress.missing_count" /></el-col>
        <el-col :span="6"><el-statistic title="关注" :value="progress.flagged_count" /></el-col>
      </template>
    </el-row>
    <el-progress :percentage="progress.progress_percent || 0" :stroke-width="20" style="margin-bottom:20px" />
    <el-card shadow="hover" style="margin-top:20px;border-radius:12px">
      <template #header><span style="font-weight:600">各小组进度</span></template>
      <el-table :data="progress.room_details || []" stripe>
        <el-table-column prop="room_number" label="编号" width="90" />
        <el-table-column prop="room_name" label="小组名" min-width="100" />
        <el-table-column prop="area_name" label="服务队" width="100" />
        <template v-if="isRegister">
          <el-table-column prop="asset_count" label="已建档学生" width="120" align="center" />
          <el-table-column label="状态" width="110" align="center">
            <template #default="{row}">
              <el-tag v-if="row.status_text === '已完成'" type="success" size="small">已完成</el-tag>
              <el-tag v-else-if="row.status_text === '待复核'" type="warning" size="small">待复核</el-tag>
              <el-tag v-else-if="row.status_text === '已驳回'" type="danger" size="small">已驳回</el-tag>
              <el-tag v-else type="info" size="small">未开始</el-tag>
            </template>
          </el-table-column>
        </template>
        <template v-else>
          <el-table-column prop="total" label="总数" width="60" align="center" />
          <el-table-column prop="confirmed" label="已确认" width="65" align="center" />
          <el-table-column label="不在家" width="70" align="center">
            <template #default="{row}">
              <el-tag v-if="row.missing > 0" type="warning" size="small" effect="dark">{{ row.missing }}</el-tag>
              <span v-else>{{ row.missing }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="pending" label="待访" width="60" align="center" />
          <el-table-column label="关注" width="60" align="center">
            <template #default="{row}">
              <el-tag v-if="row.flagged > 0" type="warning" size="small" effect="dark">{{ row.flagged }}</el-tag>
              <span v-else style="color:#c0c4cc">-</span>
            </template>
          </el-table-column>
          <el-table-column label="进度" min-width="100">
            <template #default="{row}"><el-progress :percentage="row.percent" :stroke-width="6" /></template>
          </el-table-column>
        </template>
        <el-table-column v-if="progress.need_review" label="复核状态" width="130">
          <template #default="{row}">
            <template v-if="row.review">
              <el-tag v-if="row.review.status === 'reviewed'" type="success" size="small">
                已复核
              </el-tag>
              <el-tag v-else-if="row.review.status === 'pending'" type="warning" size="small">
                待复核
              </el-tag>
              <el-tag v-else-if="row.review.status === 'rejected'" type="danger" size="small">
                已驳回
              </el-tag>
              <el-tag v-else type="info" size="small">未开始</el-tag>
            </template>
            <span v-else style="color:#c0c4cc">-</span>
          </template>
        </el-table-column>
        <el-table-column v-if="!isRegister" label="操作" width="80">
          <template #default="{row}">
            <el-button size="small" type="primary" link @click="openRoomDetail(row)">查看明细</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- Room detail drawer -->
    <el-drawer v-model="drawerVisible" :title="drawerTitle" size="75%" direction="rtl">
      <div v-loading="drawerLoading">
        <div v-for="item in roomAssets" :key="item.record_id || item.asset_id" class="asset-review-card" :class="{'flagged': item.review_status === 'flagged'}">
          <div class="asset-header">
            <div>
              <span class="asset-name">{{ item.asset_code }} {{ item.name }}</span>
              <el-tag size="small" style="margin-left:8px">{{ item.category }}</el-tag>
              <el-tag v-if="item.inventory_status==='confirmed'" type="success" size="small" style="margin-left:4px">已确认</el-tag>
              <el-tag v-else-if="item.inventory_status==='missing'" type="warning" size="small" style="margin-left:4px">不在家</el-tag>
              <el-tag v-else type="info" size="small" style="margin-left:4px">待家访</el-tag>
              <el-tag v-if="item.review_status==='flagged'" type="warning" size="small" effect="dark" style="margin-left:4px">关注</el-tag>
            </div>
            <div class="asset-actions">
              <template v-if="item.record_id">
                <el-button v-if="item.review_status!=='flagged'" size="small" type="warning" @click="flagRecord(item)">标记关注</el-button>
                <el-button v-else size="small" type="success" @click="unflagRecord(item)">取消标记</el-button>
              </template>
            </div>
          </div>
          <div v-if="item.review_status==='flagged' && item.review_comment" class="flag-comment">
            <el-icon><WarningFilled /></el-icon> {{ item.review_comment }}
          </div>
          <div class="photo-compare">
            <div class="photo-box">
              <div class="photo-label">建档照片</div>
              <el-image v-if="item.register_photo" :src="item.register_photo" :preview-src-list="[item.register_photo]" fit="cover" class="photo-img" preview-teleported />
              <div v-else class="photo-empty">无照片</div>
            </div>
            <div class="photo-arrow">→</div>
            <div class="photo-box">
              <div class="photo-label">家访照片</div>
              <el-image v-if="item.inventory_photo" :src="item.inventory_photo" :preview-src-list="[item.inventory_photo]" fit="cover" class="photo-img" preview-teleported />
              <div v-else class="photo-empty">{{ item.inventory_status === 'pending' ? '未家访' : '无照片' }}</div>
            </div>
          </div>
          <div class="asset-footer">
            <span v-if="item.used_by" style="color:#303133;font-size:14px;font-weight:500">监护人: {{ item.used_by }}</span>
            <span v-if="item.employee_name" style="color:#909399;font-size:14px" :style="item.used_by ? 'margin-left:12px' : ''">家访人: {{ item.employee_name }}</span>
            <span v-if="item.reviewer_name" style="color:#909399;font-size:14px;margin-left:12px">复核人: {{ item.reviewer_name }}</span>
            <span v-if="item.inventory_time" style="color:#909399;font-size:14px;margin-left:12px">{{ item.inventory_time }}</span>
          </div>
        </div>
        <el-empty v-if="!drawerLoading && roomAssets.length === 0" description="暂无学生" />
      </div>
    </el-drawer>

    <!-- Flag dialog -->
    <el-dialog v-model="flagDialogVisible" title="标记关注" width="400px">
      <el-input v-model="flagComment" type="textarea" :rows="3" placeholder="请输入备注说明" />
      <template #footer>
        <el-button @click="flagDialogVisible = false">取消</el-button>
        <el-button type="warning" @click="submitFlag">确认标记</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ArrowLeft, WarningFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import api from '../api'
const orgCode = useUserStore().orgCode
const taskId = useRoute().params.taskId
const progress = ref({})
const isRegister = computed(() => progress.value.task_type === 'register')

const drawerVisible = ref(false), drawerLoading = ref(false), drawerTitle = ref('')
const roomAssets = ref([])
const flagDialogVisible = ref(false), flagComment = ref(''), flagTarget = ref(null)

onMounted(() => { loadProgress() })

async function loadProgress() {
  const data = await api.get('/admin/' + orgCode + '/tasks/' + taskId + '/progress')
  progress.value = data
}

async function openRoomDetail(room) {
  drawerTitle.value = (room.room_name || room.room_number) + ' - 家访明细'
  drawerVisible.value = true
  drawerLoading.value = true
  try {
    const data = await api.get('/admin/' + orgCode + '/tasks/' + taskId + '/room/' + room.room_id + '/detail')
    roomAssets.value = data.assets || []
  } catch { roomAssets.value = [] }
  drawerLoading.value = false
}

function flagRecord(item) {
  flagTarget.value = item
  flagComment.value = ''
  flagDialogVisible.value = true
}

async function submitFlag() {
  if (!flagComment.value.trim()) return ElMessage.warning('请输入备注说明')
  await api.put('/admin/' + orgCode + '/inventory-records/' + flagTarget.value.record_id + '/flag?comment=' + encodeURIComponent(flagComment.value))
  flagTarget.value.review_status = 'flagged'
  flagTarget.value.review_comment = flagComment.value
  flagDialogVisible.value = false
  ElMessage.success('已标记')
  loadProgress()
}

async function unflagRecord(item) {
  await api.put('/admin/' + orgCode + '/inventory-records/' + item.record_id + '/unflag')
  item.review_status = 'normal'
  item.review_comment = ''
  ElMessage.success('已取消标记')
  loadProgress()
}
</script>
<style scoped>
.page-card { border-radius:12px; }
.page-toolbar { display:flex; justify-content:space-between; align-items:center; margin-bottom:16px; }
.section-title { font-size:15px; font-weight:600; color:#303133; }
.asset-review-card { border:1px solid #ebeef5; border-radius:8px; padding:16px; margin-bottom:12px; transition: all 0.2s; }
.asset-review-card.flagged { border-color:#e6a23c; background:#fdf6ec; }
.asset-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.asset-name { font-weight:600; font-size:14px; color:#303133; }
.flag-comment { background:#fef0f0; color:#f56c6c; padding:6px 10px; border-radius:4px; font-size:15px; margin-bottom:8px; display:flex; align-items:center; gap:4px; }
.photo-compare { display:flex; align-items:center; gap:12px; margin:12px 0; }
.photo-box { flex:1; text-align:center; }
.photo-label { font-size:14px; color:#909399; margin-bottom:6px; }
.photo-img { width:160px; height:160px; border-radius:6px; border:1px solid #ebeef5; }
.photo-arrow { font-size:24px; color:#c0c4cc; font-weight:bold; }
.photo-empty { width:160px; height:160px; border-radius:6px; border:1px dashed #dcdfe6; display:flex; align-items:center; justify-content:center; color:#c0c4cc; font-size:15px; margin:0 auto; }
.asset-footer { border-top:1px solid #f0f0f0; padding-top:8px; }
</style>
