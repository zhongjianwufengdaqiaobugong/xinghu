<template>
  <div class="inventory-page">
    <van-nav-bar :title="info.task_title || '学生家访'" left-arrow @click-left="goBack" />

    <div class="info-bar">
      <van-tag type="primary" size="large">{{ info.room_name || info.room_number }}</van-tag>
      <div class="employee-tag" v-if="employeeName" @click="editName">
        <van-icon name="user-o" size="14" />
        <span>{{ employeeName }}</span>
        <van-icon name="edit" size="12" color="#1989fa" />
      </div>
    </div>

    <!-- Rejection notice -->
    <div class="reject-notice" v-if="roomStatus === 'rejected'">
      <van-icon name="warning-o" color="#ee0a24" size="18" />
      <span>该小组家访被驳回，请修正后重新提交。</span>
      <span v-if="rejectReason" class="reject-reason">原因：{{ rejectReason }}</span>
    </div>

    <!-- 角色分工选项卡 -->
    <div class="role-tabs">
      <div class="role-tab" :class="{ active: activeRole === 'photo' }" @click="activeRole = 'photo'">
        <van-icon name="photograph" size="20" />
        <span>拍照确认</span>
      </div>
      <div class="role-tab" :class="{ active: activeRole === 'assess' }" @click="activeRole = 'assess'">
        <van-icon name="todo-list-o" size="20" />
        <span>评估做题</span>
      </div>
      <div class="role-tab" :class="{ active: activeRole === 'observe' }" @click="activeRole = 'observe'">
        <van-icon name="edit" size="20" />
        <span>家访手记</span>
      </div>
    </div>
    <div class="role-hint">
      {{ activeRole === 'photo' ? '拍照确认学生在位情况' : activeRole === 'assess' ? '为学生填写风险-韧性评估问卷' : '记下家访见闻，AI自动整理归档' }}
    </div>

    <!-- Asset list -->
    <van-cell-group inset :title="'本小组学生清单'" style="margin-top:4px">
      <van-cell v-for="(item, idx) in assets" :key="idx" :title="`${item.asset_code || ''} ${item.name}`" :label="item.category" clickable @click="onStudentClick(item)">
        <template #right-icon>
          <template v-if="activeRole === 'photo'">
            <van-tag v-if="item.inventory_status === 'confirmed'" type="success">已拍照</van-tag>
            <van-tag v-else-if="item.inventory_status === 'missing'" type="warning">不在家</van-tag>
            <van-tag v-else-if="item.inventory_status === 'new_found'" type="warning">新发现</van-tag>
            <van-tag v-else type="default">待拍照</van-tag>
          </template>
          <template v-else-if="activeRole === 'assess'">
            <van-tag v-if="item.has_assessment" type="success">已评估</van-tag>
            <van-tag v-else type="default">待评估</van-tag>
          </template>
          <template v-else>
            <van-tag v-if="item.has_family_bg" type="success">已记录</van-tag>
            <van-tag v-else type="default">待记录</van-tag>
          </template>
        </template>
      </van-cell>
      <van-empty v-if="assets.length === 0" description="暂无学生记录" />
    </van-cell-group>

    <!-- 三项任务进度 -->
    <div class="task-progress" v-if="assets.length > 0">
      <div class="task-progress-row">
        <span class="task-progress-label">拍照</span>
        <van-progress class="task-progress-bar" :percentage="progressPercent" stroke-width="8" :show-pivot="false" />
        <span class="task-progress-count">{{ doneCount }}/{{ totalAssets }}</span>
      </div>
      <div class="task-progress-row">
        <span class="task-progress-label">评估</span>
        <van-progress class="task-progress-bar" :percentage="assessPercent" stroke-width="8" color="#ff976a" :show-pivot="false" />
        <span class="task-progress-count">{{ assessDoneCount }}/{{ totalAssets }}</span>
      </div>
      <div class="task-progress-row">
        <span class="task-progress-label">手记</span>
        <van-progress class="task-progress-bar" :percentage="familyBgPercent" stroke-width="8" color="#07c160" :show-pivot="false" />
        <span class="task-progress-count">{{ familyBgDoneCount }}/{{ familyBgTotalCount || totalAssets }}</span>
      </div>
    </div>

    <!-- 完成家访 / 重新提交 -->
    <div class="finish-section" v-if="showFinishArea">
      <div class="family-bg-notice" v-if="familyBgPending.length > 0">
        <van-icon name="warning-o" color="#fa8c16" size="18" />
        <div class="family-bg-notice-content">
          <p class="notice-title">以下学生尚未完成家访手记：</p>
          <div class="pending-student" v-for="s in familyBgPending" :key="s.asset_id" @click="goToFamilyBg(s)">
            <span>{{ s.name }}</span>
            <van-icon name="arrow" size="12" color="#1989fa" />
          </div>
        </div>
      </div>
      <van-button v-if="roomStatus === 'rejected'" type="warning" block round size="large" :disabled="!canFinish" @click="doFinishCall">
        修改完成，重新提交复核
      </van-button>
      <van-button v-else type="primary" block round size="large" :disabled="!canFinish" @click="doFinishCall">
        完成家访
      </van-button>
    </div>

    <div style="height:20px"></div>

    <!-- Scan & Confirm Dialog -->
    <van-popup v-model:show="showConfirm" position="bottom" round closeable :style="{ maxHeight: '90vh' }">
      <div class="popup-scroll" v-if="currentAsset">
        <h3 class="confirm-title">{{ currentAsset.asset_code || '' }} {{ currentAsset.name }}</h3>
        <p class="confirm-category">{{ currentAsset.category }}</p>

        <van-cell-group inset style="margin:12px 0">
          <van-field v-model="employeeName" label="狮友" placeholder="请输入您的姓名" clearable ref="nameFieldRef" />
        </van-cell-group>

        <div class="photo-compare">
          <div class="photo-item">
            <p class="photo-label">孩子近照（选拍）</p>
            <van-uploader v-model="scanFileList" :max-count="1" :after-read="onScanFile" accept="image/*" capture="environment" />
          </div>
          <div class="photo-item">
            <p class="photo-label">家庭环境（选拍）</p>
            <van-uploader v-model="envFileList" :max-count="1" :after-read="onEnvFile" accept="image/*" capture="environment" />
          </div>
        </div>

        <div class="popup-btns">
          <van-button type="primary" block round :loading="confirming" @click="confirmAsset">确认家访</van-button>
          <van-button type="warning" block round :loading="confirming" @click="markNotHome">不在家</van-button>
        </div>
      </div>
    </van-popup>

    <!-- ===== Review Section (need_review=1) ===== -->
    <van-popup v-model:show="showReview" position="bottom" round :close-on-click-overlay="false" :style="{ height: '100vh' }">
      <div class="review-page">
        <van-nav-bar title="换人复核" left-text="返回补充" left-arrow @click-left="showReview = false" />

        <div class="review-notice">
          <van-icon name="info-o" color="#fa8c16" size="18" />
          <span>本任务需要换人复核。请将手机交给其他同事，由其完成复核。</span>
        </div>

        <van-cell-group inset style="margin:12px 16px">
          <van-field v-model="reviewerName" label="复核人" placeholder="请输入复核人姓名" clearable @update:model-value="onReviewerNameChange" />
          <van-cell title="家访人" :value="reviewInventoryBy" />
          <van-cell v-if="cleanName(reviewerName) && cleanName(reviewerName) === cleanName(reviewInventoryBy)" title="" value="复核人必须与家访人不同" value-class="warn-text" />
          <van-cell v-else-if="reviewerChecking" title="" value="验证中..." value-class="hint-text" />
        </van-cell-group>
        <div v-if="reviewerSuggestions.length > 0" class="reviewer-suggestions">
          <div class="suggestion-item" v-for="s in reviewerSuggestions" :key="s" @click="pickReviewerSuggestion(s)">{{ s }}</div>
        </div>

        <div v-if="reviewerNameValid" class="review-list">
          <div class="review-card" v-for="(item, idx) in reviewRecords" :key="idx">
            <div class="review-card-header">
              <span class="review-asset-code">{{ item.asset_code }}</span>
              <span class="review-asset-name">{{ item.asset_name }}</span>
              <van-tag v-if="item.status === 'missing'" type="warning" size="small">不在家</van-tag>
              <van-tag v-else-if="item.status === 'new_found'" type="warning" size="small">新发现</van-tag>
              <van-tag v-else type="success" size="small">已家访</van-tag>
            </div>
            <div class="photo-compare" v-if="item.status !== 'missing'">
              <div class="photo-item">
                <p class="photo-label">孩子近照</p>
                <van-image v-if="item.inventory_photo" :src="item.inventory_photo" width="120" height="120" fit="cover" radius="8" @click="showImagePreview({ images: [item.inventory_photo, item.inventory_env_photo].filter(Boolean) })" />
                <div v-else class="no-photo">未拍</div>
              </div>
              <div class="photo-item">
                <p class="photo-label">家庭环境</p>
                <van-image v-if="item.inventory_env_photo" :src="item.inventory_env_photo" width="120" height="120" fit="cover" radius="8" @click="showImagePreview({ images: [item.inventory_photo, item.inventory_env_photo].filter(Boolean), startPosition: 1 })" />
                <div v-else class="no-photo">未拍</div>
              </div>
            </div>
          </div>
          <van-empty v-if="reviewRecords.length === 0" description="暂无家访记录" />
        </div>

        <div style="height:80px"></div>
        <div class="bottom-actions review-btns" v-if="reviewerNameValid">
          <van-button type="danger" round size="large" :loading="submittingReview" @click="showRejectDialog = true" style="flex:1">驳回</van-button>
          <van-button type="primary" round size="large" :loading="submittingReview" @click="submitReview('approve')" style="flex:2">确认通过</van-button>
        </div>
      </div>
    </van-popup>

    <!-- Reject reason dialog -->
    <van-dialog v-model:show="showRejectDialog" title="驳回家访" show-cancel-button @confirm="submitReview('reject')">
      <div style="padding:16px">
        <van-field v-model="rejectReasonInput" label="原因" type="textarea" rows="2" placeholder="选填，填写驳回原因" />
      </div>
    </van-dialog>

    <!-- 不在家后可选评估 -->
    <van-dialog v-model:show="showNotHomeAssess" title="是否评估" show-cancel-button
      confirm-button-text="去评估" cancel-button-text="跳过"
      @confirm="doNotHomeAssess" @cancel="showNotHomeAssess = false">
      <div style="padding:20px 16px;text-align:center">
        <van-icon name="todo-list-o" size="40" color="#ff976a" />
        <p style="margin-top:12px;font-size:14px;color:#323233"><b>{{ notHomeAssetName }}</b> 不在家</p>
        <p style="font-size:12px;color:#969799;margin-top:4px">虽然不在家，仍可根据已有信息填写评估</p>
      </div>
    </van-dialog>

    <!-- Name input dialog (shown on first entry) -->
    <van-dialog v-model:show="showNameDialog" title="请输入您的姓名" :show-cancel-button="!!employeeName" @confirm="onNameConfirm" :close-on-click-overlay="false" :before-close="beforeNameClose">
      <div style="padding:20px 16px">
        <van-field v-model="nameInput" placeholder="请输入姓名（必填）" clearable size="large" maxlength="20"
          left-icon="user-o" @update:model-value="onNameInput" />
        <div v-if="nameSuggestions.length > 0" class="name-suggestions">
          <div class="suggestion-item" v-for="s in nameSuggestions" :key="s" @click="pickSuggestion(s)">{{ s }}</div>
        </div>
        <p style="font-size:12px;color:#969799;margin-top:8px;padding-left:4px">姓名将用于标记本次家访记录</p>
      </div>
    </van-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast as _showToast, showSuccessToast, showLoadingToast, showImagePreview } from 'vant'
import api from '../api'
import compressImage from '../utils/compressImage'

function showToast(msg) { _showToast({ message: msg, position: 'top', duration: 3000, className: 'error-toast' }) }

const route = useRoute()
const router = useRouter()
const orgCode = route.params.orgCode
const info = ref(JSON.parse(sessionStorage.getItem('m_info') || '{}'))
const assets = ref([])
const showConfirm = ref(false)
const currentAsset = ref(null)
const confirming = ref(false)
const scanFileList = ref([])
const scanFile = ref(null)
const envFileList = ref([])
const envFile = ref(null)
const employeeName = ref('')
const nameFieldRef = ref(null)

const showNameDialog = ref(false)
const nameInput = ref('')
const roomStatus = ref('not_started')

// 角色分工
const activeRole = ref('photo')
const rejectReason = ref('')

function cleanName(val) { return val ? val.replace(/ /g, '').replace(/\u3000/g, '').trim() : '' }

// 家访确认后直接进入评估（强制）
function goToAssessment(assetId, assetName) {
  router.push({
    path: `/assessment/${orgCode}/${assetId}`,
    query: {
      taskId: info.value.task_id,
      assessor: cleanName(employeeName.value),
      name: assetName
    }
  })
}

// Review state
const showReview = ref(false)
const reviewerName = ref('')
const reviewInventoryBy = ref('')
const reviewRecords = ref([])
const submittingReview = ref(false)
const showRejectDialog = ref(false)
const rejectReasonInput = ref('')

const needReview = computed(() => info.value.need_review === 1 || info.value.need_review === true)
const reviewerNameValid = computed(() => {
  const name = cleanName(reviewerName.value)
  return name.length > 0 && name !== cleanName(reviewInventoryBy.value) && reviewerVerified.value
})
const reviewerVerified = ref(false)
const reviewerSuggestions = ref([])
const reviewerChecking = ref(false)
let reviewerVerifyTimer = null
let reviewerSuggestTimer = null

async function onReviewerNameChange() {
  reviewerVerified.value = false
  reviewerChecking.value = true
  reviewerSuggestions.value = []
  const name = cleanName(reviewerName.value)
  if (!name) { reviewerChecking.value = false; return }
  if (name === cleanName(reviewInventoryBy.value)) { reviewerChecking.value = false; return }

  // Fuzzy search for suggestions
  clearTimeout(reviewerSuggestTimer)
  reviewerSuggestTimer = setTimeout(async () => {
    try {
      const res = await api.get(`/mobile/${orgCode}/employees/suggest`, { params: { q: name } })
      // Filter out the inventory person
      const inv = cleanName(reviewInventoryBy.value)
      reviewerSuggestions.value = (res || []).filter(n => cleanName(n) !== inv)
    } catch (e) { /* ignore */ }
  }, 300)

  // Verify name
  clearTimeout(reviewerVerifyTimer)
  reviewerVerifyTimer = setTimeout(async () => {
    try {
      const fd = new FormData()
      fd.append('name', name)
      await api.post(`/mobile/${orgCode}/verify-name`, fd, { _silent: true })
      reviewerVerified.value = true
    } catch (e) {
      reviewerVerified.value = false
    }
    reviewerChecking.value = false
  }, 500)
}

function pickReviewerSuggestion(name) {
  reviewerName.value = name
  reviewerSuggestions.value = []
  // Trigger verification
  onReviewerNameChange()
}

const totalAssets = computed(() => assets.value.filter(a => a.inventory_status !== 'new_found').length)
const doneCount = computed(() => assets.value.filter(a => a.inventory_status === 'confirmed' || a.inventory_status === 'missing').length)
const progressPercent = computed(() => totalAssets.value > 0 ? Math.round(doneCount.value / totalAssets.value * 100) : 0)

// 评估做题完成状态
const assessDoneCount = computed(() => assets.value.filter(a => a.inventory_status !== 'new_found' && a.has_assessment).length)
const assessPercent = computed(() => totalAssets.value > 0 ? Math.round(assessDoneCount.value / totalAssets.value * 100) : 0)

// 家访手记（家庭背景）完成状态 - 仅对在家(confirmed)的学生要求
const allPhotoDone = computed(() => {
  const originals = assets.value.filter(a => a.inventory_status !== 'new_found')
  return originals.length > 0 && originals.every(a => a.inventory_status === 'confirmed' || a.inventory_status === 'missing')
})
const familyBgPending = computed(() => assets.value.filter(a => a.inventory_status === 'confirmed' && !a.has_family_bg))
const familyBgDoneCount = computed(() => assets.value.filter(a => a.inventory_status === 'confirmed' && a.has_family_bg).length)
const familyBgTotalCount = computed(() => assets.value.filter(a => a.inventory_status === 'confirmed').length)
const familyBgPercent = computed(() => familyBgTotalCount.value > 0 ? Math.round(familyBgDoneCount.value / familyBgTotalCount.value * 100) : 0)
const canFinish = computed(() => allPhotoDone.value && familyBgPending.value.length === 0)
const showFinishArea = computed(() => {
  if (roomStatus.value === 'inventoried' || roomStatus.value === 'completed') return false
  if (roomStatus.value === 'rejected') return true
  return allPhotoDone.value
})

function goToFamilyBg(item) {
  activeRole.value = 'observe'
  if (!employeeName.value.trim()) return showToast('请先输入姓名')
  router.push({
    path: `/family-background/${orgCode}/${item.asset_id}`,
    query: { taskId: info.value.task_id, recorder: cleanName(employeeName.value) }
  })
}

function goBack() {
  router.back()
}

async function loadAssets() {
  try {
    const res = await api.get(`/mobile/${orgCode}/inventory/${info.value.task_id}/room/${info.value.room_id}`)
    assets.value = res.assets || res
    roomStatus.value = res.room_status || 'not_started'
    rejectReason.value = res.reject_reason || ''
  } catch (e) {
    assets.value = []
  }
}

function onStudentClick(item) {
  if (item.inventory_status === 'new_found') return
  if (activeRole.value === 'photo') {
    startScan(item)
  } else if (activeRole.value === 'assess') {
    if (!employeeName.value.trim()) {
      nameInput.value = ''
      showNameDialog.value = true
      return
    }
    try {
      goToAssessment(item.asset_id, item.name)
    } catch (e) {
      showToast('跳转评估页面失败：' + (e.message || '未知错误'))
    }
  } else {
    if (!employeeName.value.trim()) {
      nameInput.value = ''
      showNameDialog.value = true
      return
    }
    router.push({
      path: `/family-background/${orgCode}/${item.asset_id}`,
      query: { taskId: info.value.task_id, recorder: cleanName(employeeName.value) }
    })
  }
}

function startScan(item) {
  if (item.inventory_status === 'new_found') return
  if (item.inventory_status !== 'pending' && roomStatus.value !== 'rejected') return showToast('该学生已拍照确认，如需重新拍照请联系复核人驳回')
  currentAsset.value = item
  scanFileList.value = []
  scanFile.value = null
  envFileList.value = []
  envFile.value = null
  showConfirm.value = true
}

async function onScanFile(file) { scanFile.value = await compressImage(file.file) }
async function onEnvFile(file) { envFile.value = await compressImage(file.file) }

async function confirmAsset() {
  if (!employeeName.value.trim()) return showToast('请输入家访人姓名')
  confirming.value = true
  try {
    const fd = new FormData()
    fd.append('task_id', info.value.task_id)
    fd.append('asset_id', currentAsset.value.asset_id)
    fd.append('room_id', info.value.room_id)
    fd.append('employee_name', cleanName(employeeName.value))
    fd.append('status', 'confirmed')
    if (scanFile.value) fd.append('photo', scanFile.value)
    if (envFile.value) fd.append('photo_env', envFile.value)
    await api.post(`/mobile/${orgCode}/inventory/confirm`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    showSuccessToast('确认成功')
    showConfirm.value = false
    await loadAssets()
  } catch (e) { /* handled */ }
  confirming.value = false
}

// 不在家后可选评估
const showNotHomeAssess = ref(false)
const notHomeAssetId = ref(null)
const notHomeAssetName = ref('')

async function markNotHome() {
  if (!employeeName.value.trim()) return showToast('请输入家访人姓名')
  confirming.value = true
  try {
    const fd = new FormData()
    fd.append('task_id', info.value.task_id)
    fd.append('asset_id', currentAsset.value.asset_id)
    fd.append('room_id', info.value.room_id)
    fd.append('employee_name', cleanName(employeeName.value))
    fd.append('status', 'missing')
    await api.post(`/mobile/${orgCode}/inventory/confirm`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    showSuccessToast('已标记不在家')
    notHomeAssetId.value = currentAsset.value.asset_id
    notHomeAssetName.value = currentAsset.value.name
    showConfirm.value = false
    await loadAssets()
    // 提示可选评估
    showNotHomeAssess.value = true
  } catch (e) { /* handled */ }
  confirming.value = false
}

function doNotHomeAssess() {
  showNotHomeAssess.value = false
  goToAssessment(notHomeAssetId.value, notHomeAssetName.value)
}

async function doFinishCall() {
  if (roomStatus.value === 'inventoried' || roomStatus.value === 'completed') return
  if (familyBgPending.value.length > 0) {
    showToast('请先完成所有学生的家访手记')
    return
  }
  const toast = showLoadingToast({ message: '正在提交...', forbidClick: true, duration: 0 })
  try {
    const fd = new FormData()
    fd.append('employee_name', cleanName(employeeName.value))
    const res = await api.post(
      `/mobile/${orgCode}/inventory/${info.value.task_id}/room/${info.value.room_id}/complete`,
      fd, { headers: { 'Content-Type': 'multipart/form-data' } }
    )
    toast.close()
    // 同步前端状态，防止重复触发
    roomStatus.value = res.need_review ? 'inventoried' : 'completed'
    if (res.need_review) {
      loadReviewData()
    } else {
      router.push('/done')
    }
  } catch (e) {
    toast.close()
  }
}

async function loadReviewData() {
  try {
    const res = await api.get(`/mobile/${orgCode}/inventory/${info.value.task_id}/room/${info.value.room_id}/review-data`)
    reviewInventoryBy.value = res.inventory_by || ''
    reviewRecords.value = res.records || []
    reviewerName.value = ''
    showReview.value = true
  } catch (e) {
    showToast('加载复核数据失败')
  }
}

async function submitReview(action) {
  const name = cleanName(reviewerName.value)
  if (!name) return showToast('请输入复核人姓名')
  if (name === cleanName(reviewInventoryBy.value)) return showToast('复核人必须与家访人不同')

  submittingReview.value = true
  try {
    const fd = new FormData()
    fd.append('reviewer_name', name)
    fd.append('action', action)
    if (action === 'reject') fd.append('reject_reason', rejectReasonInput.value || '')
    await api.post(
      `/mobile/${orgCode}/inventory/${info.value.task_id}/room/${info.value.room_id}/submit-review`,
      fd, { headers: { 'Content-Type': 'multipart/form-data' } }
    )
    if (action === 'reject') {
      showSuccessToast('已驳回')
      showRejectDialog.value = false
      showReview.value = false
      rejectReasonInput.value = ''
      loadAssets()
    } else {
      showReview.value = false
      router.push('/done')
    }
  } catch (e) { /* handled */ }
  submittingReview.value = false
}

onMounted(() => {
  // Restore saved name from sessionStorage
  const saved = sessionStorage.getItem('m_employee_name')
  if (saved) {
    employeeName.value = saved
  }
  loadAssets().then(() => {
    // If no name set, prompt user to enter
    if (!employeeName.value) {
      nameInput.value = ''
      showNameDialog.value = true
    }
    // If room is in "inventoried" state (awaiting review), auto-show review panel
    if (roomStatus.value === 'inventoried' && needReview.value) {
      loadReviewData()
    }
  })
})

function onNameConfirm() {
  // handled by beforeNameClose
}

const nameSuggestions = ref([])
let suggestTimer = null

async function onNameInput(val) {
  nameSuggestions.value = []
  clearTimeout(suggestTimer)
  const keyword = cleanName(val)
  if (!keyword) return
  suggestTimer = setTimeout(async () => {
    try {
      const res = await api.get(`/mobile/${orgCode}/employees/suggest`, { params: { q: keyword } })
      nameSuggestions.value = res || []
    } catch (e) { /* ignore */ }
  }, 300)
}

function pickSuggestion(name) {
  nameInput.value = name
  nameSuggestions.value = []
}

async function beforeNameClose(action) {
  if (action === 'confirm') {
    const name = cleanName(nameInput.value)
    if (!name) {
      showToast('请输入姓名')
      return false
    }
    try {
      const fd = new FormData()
      fd.append('name', name)
      await api.post(`/mobile/${orgCode}/verify-name`, fd)
      employeeName.value = name
      sessionStorage.setItem('m_employee_name', name)
      return true
    } catch (e) {
      return false
    }
  }
  return true
}

function editName() {
  nameInput.value = employeeName.value
  showNameDialog.value = true
}
</script>

<style scoped>
.inventory-page { min-height: 100vh; background: #f7f8fa; padding-bottom: 20px; }
.info-bar { display: flex; align-items: center; gap: 12px; padding: 12px 16px; background: #fff; flex-wrap: wrap; }

/* 角色分工选项卡 */
.role-tabs { display: flex; gap: 0; background: #fff; margin-top: 1px; padding: 12px 16px 0; }
.role-tab {
  flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px;
  padding: 10px 0; border-radius: 10px; font-size: 12px; color: #969799;
  cursor: pointer; transition: all 0.2s; border: 2px solid transparent;
}
.role-tab.active { color: #1989fa; background: #ecf5ff; border-color: #1989fa; font-weight: 600; }
.role-hint { font-size: 12px; color: #969799; text-align: center; padding: 6px 16px 0; background: #fff; }

.employee-tag {
  display: flex; align-items: center; gap: 4px;
  padding: 4px 10px; background: #e8f4ff; border-radius: 20px;
  font-size: 13px; color: #1989fa; cursor: pointer;
}
.task-progress { padding: 12px 16px; background: #fff; margin-top: 12px; border-radius: 8px; margin-left: 12px; margin-right: 12px; }
.task-progress-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.task-progress-row:last-child { margin-bottom: 0; }
.task-progress-label { font-size: 13px; color: #646566; width: 28px; flex-shrink: 0; text-align: right; }
.task-progress-bar { flex: 1; }
.task-progress-count { font-size: 12px; color: #969799; width: 36px; flex-shrink: 0; text-align: right; }
.confirm-title { font-size: 18px; color: #323233; }
.confirm-category { font-size: 13px; color: #969799; margin-top: 4px; }
.photo-compare { display: flex; gap: 20px; margin-top: 16px; justify-content: center; }
.photo-item { text-align: center; }
.photo-label { font-size: 13px; color: #969799; margin-bottom: 8px; }
.photo-section { padding: 12px 0 0; }
.section-label { font-size: 14px; color: #969799; margin-bottom: 8px; }
.popup-scroll {
  padding: 20px 16px;
  overflow-y: auto;
  max-height: calc(90vh - 40px);
  -webkit-overflow-scrolling: touch;
}
.popup-btns {
  display: flex;
  gap: 10px;
  padding: 16px 0;
  position: sticky;
  bottom: 0;
  background: #fff;
}
.bottom-actions {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 12px 16px;
  padding-bottom: max(12px, env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -2px 12px rgba(0,0,0,0.06);
  z-index: 100;
}

/* Review styles */
.review-page { height: 100vh; display: flex; flex-direction: column; background: #f7f8fa; overflow-y: auto; }
.review-notice {
  display: flex; align-items: flex-start; gap: 8px;
  margin: 12px 16px; padding: 12px 14px;
  background: #fff7e6; border: 1px solid #ffe7ba; border-radius: 8px;
  font-size: 13px; color: #d46b08; line-height: 1.5;
}
.review-list { padding: 0 16px; flex: 1; }
.review-card {
  background: #fff; border-radius: 10px; padding: 14px;
  margin-bottom: 10px; box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.review-card-header {
  display: flex; align-items: center; gap: 8px; margin-bottom: 8px;
}
.review-asset-code { font-size: 13px; color: #969799; }
.review-asset-name { flex: 1; font-size: 15px; font-weight: 500; color: #323233; }
.no-photo {
  width: 120px; height: 120px; background: #f5f5f5;
  border-radius: 8px; display: flex; align-items: center;
  justify-content: center; color: #c0c4cc; font-size: 14px;
}
.review-btns { display: flex; gap: 12px; }
.reject-notice {
  display: flex; align-items: flex-start; gap: 8px; flex-wrap: wrap;
  margin: 12px 16px; padding: 12px 14px;
  background: #fff1f0; border: 1px solid #ffa39e; border-radius: 8px;
  font-size: 13px; color: #cf1322; line-height: 1.5;
}
.reject-reason { display: block; width: 100%; margin-top: 4px; color: #595959; }
.warn-text { color: #ee0a24 !important; font-size: 12px; }
.hint-text { color: #969799 !important; font-size: 12px; }
.name-suggestions, .reviewer-suggestions {
  display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px;
}
.reviewer-suggestions { padding: 8px 16px; margin: 0 16px; }
.suggestion-item {
  padding: 6px 14px; background: #e8f4ff; border-radius: 16px;
  font-size: 14px; color: #1989fa; cursor: pointer;
}

/* 完成家访区域 */
.finish-section { padding: 16px; }
.family-bg-notice {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 12px 14px; margin-bottom: 14px;
  background: #fff7e6; border: 1px solid #ffe7ba; border-radius: 10px;
}
.family-bg-notice-content { flex: 1; }
.notice-title { font-size: 13px; color: #d46b08; margin-bottom: 8px; font-weight: 500; }
.pending-student {
  display: flex; align-items: center; justify-content: space-between;
  padding: 8px 12px; margin-bottom: 6px;
  background: #fff; border-radius: 8px; cursor: pointer;
  font-size: 14px; color: #323233;
}
.pending-count { color: #fa8c16; font-weight: 500; }
</style>
