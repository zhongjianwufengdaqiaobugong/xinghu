<template>
  <div class="register-page">
    <van-nav-bar :title="info.task_title || '首次建档'" left-arrow @click-left="goBack" />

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
      <span>该小组建档被驳回，请修正后重新提交。</span>
      <span v-if="rejectReason" class="reject-reason">原因：{{ rejectReason }}</span>
    </div>

    <!-- Asset list already submitted -->
    <van-cell-group inset :title="hasEditableAssets ? '已建档学生（点击可修改）' : '已上报学生'" v-if="submittedAssets.length > 0" style="margin-top:12px">
      <van-cell v-for="a in submittedAssets" :key="a.id" :title="a.name" :label="a.category_name"
        :clickable="a.status !== 'approved'" @click="a.status !== 'approved' && openEditAsset(a)">
        <template #right-icon>
          <div style="display:flex;align-items:center;gap:6px">
            <van-tag :type="a.status === 'approved' ? 'success' : a.status === 'rejected' ? 'danger' : 'warning'" size="small">
              {{ a.status === 'approved' ? '已审核' : a.status === 'rejected' ? '已驳回' : '待审核' }}
            </van-tag>
            <van-icon v-if="a.status !== 'approved'" name="arrow" color="#969799" />
          </div>
        </template>
      </van-cell>
    </van-cell-group>

    <!-- Add new asset form -->
    <van-cell-group inset title="上报新学生" style="margin-top:12px">
      <van-field v-model="selectedCategoryName" is-link readonly label="分类" placeholder="请选择" @click="showCategoryPicker = true" />
      <van-field v-model="form.name" label="姓名" :placeholder="namePlaceholder" />
      <van-field v-model="form.used_by" label="监护人" placeholder="监护人姓名" clearable />
      <van-field v-model="form.custom_name" label="备注" placeholder="可选，如有特殊说明" />
    </van-cell-group>

    <div class="photo-section">
      <p class="section-label">拍照上传</p>
      <van-uploader v-model="fileList" :max-count="1" :after-read="onFileRead" accept="image/*" capture="environment" />
    </div>

    <!-- Spacer for fixed bottom buttons -->
    <div style="height:90px"></div>

    <!-- Fixed bottom action buttons -->
    <div class="bottom-actions">
      <van-button v-if="roomStatus === 'rejected'" type="warning" block round size="large" @click="finishRegister" style="margin-bottom:8px">
        修改完成，重新提交复核
      </van-button>
      <van-button type="primary" block round size="large" :loading="submitting" @click="submitAsset" :disabled="!canSubmit">
        建立学生档案
      </van-button>
    </div>

    <!-- Success Dialog with choice -->
    <van-dialog v-model:show="showSuccessDialog" title="新建学生完毕" :show-cancel-button="true"
      confirm-button-text="继续建档" cancel-button-text="完成提交" theme="round-button"
      @cancel="finishRegister">
      <div style="padding:24px 16px;text-align:center">
        <div style="font-size:48px;margin-bottom:12px">✅</div>
        <p style="font-size:16px;color:#323233"><b>{{ successAssetName }}</b> 已成功建档</p>
        <p style="font-size:13px;color:#969799;margin-top:8px">点击"继续建档"添加更多学生，或点击"完成提交"结束本小组建档</p>
      </div>
    </van-dialog>

    <!-- Category Picker (two-level) -->
    <van-popup v-model:show="showCategoryPicker" position="bottom" round>
      <van-picker :columns="categoryColumns" @confirm="onCategoryConfirm" @cancel="showCategoryPicker = false" />
    </van-popup>

    <!-- Name input dialog -->
    <van-dialog v-model:show="showNameDialog" title="请输入您的姓名" :show-cancel-button="!!employeeName" @confirm="onNameConfirm" :close-on-click-overlay="false" :before-close="beforeNameClose">
      <div style="padding:20px 16px">
        <van-field v-model="nameInput" placeholder="请输入姓名（必填）" clearable size="large" maxlength="20"
          left-icon="user-o" @update:model-value="onNameInput" />
        <div v-if="nameSuggestions.length > 0" class="name-suggestions">
          <div class="suggestion-item" v-for="s in nameSuggestions" :key="s" @click="pickSuggestion(s)">{{ s }}</div>
        </div>
        <p style="font-size:12px;color:#969799;margin-top:8px;padding-left:4px">姓名将用于标记本次建档记录</p>
      </div>
    </van-dialog>

    <!-- Edit Asset Popup (for rejected room) -->
    <van-popup v-model:show="showEditAsset" position="bottom" round closeable :style="{ maxHeight: '90vh' }">
      <div class="popup-scroll" v-if="editingAsset">
        <h3 style="font-size:17px;margin-bottom:16px">修改学生信息</h3>
        <van-cell-group inset>
          <van-field v-model="editCategoryName" is-link readonly label="分类" placeholder="请选择" @click="showEditCategoryPicker = true" />
          <van-field v-model="editForm.name" label="姓名" :placeholder="editNamePlaceholder" />
          <van-field v-model="editForm.used_by" label="监护人" placeholder="监护人姓名" clearable />
        </van-cell-group>
        <div class="photo-section">
          <p class="section-label">当前照片（点击可预览）</p>
          <van-image v-if="editingAsset.photo_path && editFileList.length === 0" :src="editingAsset.photo_path" width="120" height="120" fit="cover" radius="8" @click="showImagePreview({ images: [editingAsset.photo_path] })" />
          <p class="section-label" style="margin-top:12px">重新拍照（可选）</p>
          <van-uploader v-model="editFileList" :max-count="1" :after-read="onEditFileRead" accept="image/*" capture="environment" />
        </div>
        <div style="padding:16px 0">
          <van-button type="primary" block round :loading="editSubmitting" @click="submitEditAsset">保存修改</van-button>
        </div>
      </div>
    </van-popup>

    <!-- Edit Category Picker -->
    <van-popup v-model:show="showEditCategoryPicker" position="bottom" round>
      <van-picker :columns="categoryColumns" @confirm="onEditCategoryConfirm" @cancel="showEditCategoryPicker = false" />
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
          <van-cell title="建档人" :value="reviewRegisterBy" />
          <van-cell v-if="cleanName(reviewerName) && cleanName(reviewerName) === cleanName(reviewRegisterBy)" title="" value="复核人必须与建档人不同" value-class="warn-text" />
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
              <van-tag v-if="item.status === 'pending'" type="warning" size="small">待审核</van-tag>
              <van-tag v-else type="success" size="small">{{ item.status }}</van-tag>
            </div>
            <div class="photo-compare">
              <div class="photo-item">
                <p class="photo-label">建档照片</p>
                <van-image v-if="item.photo_path" :src="item.photo_path" width="120" height="120" fit="cover" radius="8" @click="showImagePreview({ images: [item.photo_path] })" />
                <div v-else class="no-photo">无</div>
              </div>
            </div>
          </div>
          <van-empty v-if="reviewRecords.length === 0" description="暂无建档记录" />
        </div>

        <div style="height:80px"></div>
        <div class="bottom-actions review-btns" v-if="reviewerNameValid">
          <van-button type="danger" round size="large" :loading="submittingReview" @click="showRejectDialog = true" style="flex:1">驳回</van-button>
          <van-button type="primary" round size="large" :loading="submittingReview" @click="submitReview('approve')" style="flex:2">确认通过</van-button>
        </div>
      </div>
    </van-popup>

    <!-- Reject reason dialog -->
    <van-dialog v-model:show="showRejectDialog" title="驳回建档" show-cancel-button @confirm="submitReview('reject')">
      <div style="padding:16px">
        <van-field v-model="rejectReasonInput" label="原因" type="textarea" rows="2" placeholder="选填，填写驳回原因" />
      </div>
    </van-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast as _showToast, showSuccessToast, showImagePreview } from 'vant'
import api from '../api'
import compressImage from '../utils/compressImage'

function showToast(msg) { _showToast({ message: msg, position: 'top', duration: 3000, className: 'error-toast' }) }

const route = useRoute()
const router = useRouter()
const orgCode = route.params.orgCode
const info = ref(JSON.parse(sessionStorage.getItem('m_info') || '{}'))
const submittedAssets = ref([])
const categories = ref([])
const showCategoryPicker = ref(false)
const fileList = ref([])
const submitting = ref(false)
const selectedFile = ref(null)
const selectedCategoryName = ref('')
const employeeName = ref('')
const showNameDialog = ref(false)
const nameInput = ref('')
const showSuccessDialog = ref(false)
const successAssetName = ref('')
const roomStatus = ref('not_started')
const rejectReason = ref('')

const form = reactive({ category_id: null, name: '', custom_name: '', used_by: '' })

const namePlaceholder = computed(() => {
  if (!selectedCategoryName.value) return '请先选择类别'
  return '请输入学生姓名'
})

// Edit asset state (for rejected room)
const showEditAsset = ref(false)
const editingAsset = ref(null)
const editCategoryName = ref('')
const editForm = reactive({ category_id: null, name: '', used_by: '' })
const editFileList = ref([])
const editFile = ref(null)
const editSubmitting = ref(false)
const showEditCategoryPicker = ref(false)
const editNamePlaceholder = computed(() => {
  if (!editCategoryName.value) return '请输入学生姓名'
  return '请输入学生姓名'
})

function cleanName(val) { return val ? val.replace(/ /g, '').replace(/\u3000/g, '').trim() : '' }

// Review state
const showReview = ref(false)
const reviewerName = ref('')
const reviewRegisterBy = ref('')
const reviewRecords = ref([])
const submittingReview = ref(false)
const showRejectDialog = ref(false)
const rejectReasonInput = ref('')
const reviewerVerified = ref(false)
const reviewerSuggestions = ref([])
const reviewerChecking = ref(false)
let reviewerVerifyTimer = null
let reviewerSuggestTimer = null

const needReview = computed(() => info.value.need_review === 1 || info.value.need_review === true)
const reviewerNameValid = computed(() => {
  const name = cleanName(reviewerName.value)
  return name.length > 0 && name !== cleanName(reviewRegisterBy.value) && reviewerVerified.value
})

async function onReviewerNameChange() {
  reviewerVerified.value = false
  reviewerChecking.value = true
  reviewerSuggestions.value = []
  const name = cleanName(reviewerName.value)
  if (!name) { reviewerChecking.value = false; return }
  if (name === cleanName(reviewRegisterBy.value)) { reviewerChecking.value = false; return }

  // Fuzzy search for suggestions
  clearTimeout(reviewerSuggestTimer)
  reviewerSuggestTimer = setTimeout(async () => {
    try {
      const res = await api.get(`/mobile/${orgCode}/employees/suggest`, { params: { q: name } })
      const reg = cleanName(reviewRegisterBy.value)
      reviewerSuggestions.value = (res || []).filter(n => cleanName(n) !== reg)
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
  onReviewerNameChange()
}

const categoryColumns = computed(() => {
  const cols = []
  for (const cat of categories.value) {
    if (cat.children && cat.children.length > 0) {
      for (const sub of cat.children) {
        cols.push({ text: `${cat.name} - ${sub.name}`, value: sub.id })
      }
    } else {
      cols.push({ text: cat.name, value: cat.id })
    }
  }
  return cols
})

const canSubmit = computed(() => form.category_id && form.name.trim() && selectedFile.value && employeeName.value.trim())
const hasEditableAssets = computed(() => submittedAssets.value.some(a => a.status !== 'approved'))

function goBack() {
  router.back()
}

function onCategoryConfirm({ selectedOptions }) {
  const opt = selectedOptions[0]
  form.category_id = opt.value
  selectedCategoryName.value = opt.text
  form.name = ''
  showCategoryPicker.value = false
}

async function onFileRead(file) {
  selectedFile.value = await compressImage(file.file)
}

async function loadCategories() {
  categories.value = await api.get(`/mobile/${orgCode}/categories`)
}

async function loadSubmitted() {
  try {
    const params = {}
    if (info.value.task_id) params.task_id = info.value.task_id
    const res = await api.get(`/mobile/${orgCode}/rooms/${info.value.room_id}/assets`, { params })
    submittedAssets.value = res || []
  } catch (e) { submittedAssets.value = [] }
}

async function loadRoomStatus() {
  try {
    const res = await api.get(`/mobile/${orgCode}/register/${info.value.task_id}/room/${info.value.room_id}/status`)
    roomStatus.value = res.room_status || 'not_started'
    rejectReason.value = res.reject_reason || ''
  } catch (e) { /* ignore */ }
}

async function submitAsset() {
  if (!employeeName.value.trim()) return showToast('请先输入您的姓名')
  if (!canSubmit.value) return showToast('请填写完整并上传照片')
  submitting.value = true
  try {
    const fd = new FormData()
    fd.append('task_id', info.value.task_id)
    fd.append('room_id', info.value.room_id)
    fd.append('category_id', form.category_id)
    fd.append('name', form.name)
    fd.append('custom_name', form.custom_name || '')
    fd.append('employee_name', cleanName(employeeName.value))
    if (form.used_by.trim()) fd.append('used_by', form.used_by.trim())
    fd.append('photo', selectedFile.value)
    const assetName = form.name
    await api.post(`/mobile/${orgCode}/assets/register`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    showSuccessDialog.value = true
    successAssetName.value = assetName
    form.category_id = null; form.name = ''; form.custom_name = ''; form.used_by = ''
    selectedCategoryName.value = ''; fileList.value = []; selectedFile.value = null
    loadSubmitted()
    // 新增学生后重置小组状态，允许重新提交复核（与家访流程 submitNewAsset 逻辑一致）
    if (roomStatus.value === 'inventoried') {
      roomStatus.value = 'not_started'
    }
  } catch (e) { /* handled */ }
  submitting.value = false
}

function openEditAsset(asset) {
  editingAsset.value = asset
  editForm.category_id = asset.category_id
  editForm.name = asset.name
  editForm.used_by = asset.used_by || ''
  editCategoryName.value = asset.category_name || ''
  editFileList.value = []
  editFile.value = null
  showEditAsset.value = true
}

async function onEditFileRead(file) { editFile.value = await compressImage(file.file) }

function onEditCategoryConfirm({ selectedOptions }) {
  const opt = selectedOptions[0]
  editForm.category_id = opt.value
  editCategoryName.value = opt.text
  editForm.name = ''
  showEditCategoryPicker.value = false
}

async function submitEditAsset() {
  if (!editForm.name.trim()) return showToast('请输入学生姓名')
  if (!editForm.category_id) return showToast('请选择分类')
  editSubmitting.value = true
  try {
    const fd = new FormData()
    fd.append('category_id', editForm.category_id)
    fd.append('name', editForm.name)
    fd.append('employee_name', cleanName(employeeName.value))
    fd.append('used_by', editForm.used_by.trim())
    if (editFile.value) fd.append('photo', editFile.value)
    await api.put(`/mobile/${orgCode}/assets/${editingAsset.value.id}/update`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    showSuccessToast('修改成功')
    showEditAsset.value = false
    loadSubmitted()
  } catch (e) { /* handled */ }
  editSubmitting.value = false
}

async function finishRegister() {
  if (!employeeName.value.trim()) return showToast('请先输入您的姓名')
  if (roomStatus.value === 'inventoried' || roomStatus.value === 'completed') return
  try {
    const fd = new FormData()
    fd.append('employee_name', cleanName(employeeName.value))
    const res = await api.post(
      `/mobile/${orgCode}/register/${info.value.task_id}/room/${info.value.room_id}/complete`,
      fd, { headers: { 'Content-Type': 'multipart/form-data' } }
    )
    // 同步前端状态，防止重复触发
    roomStatus.value = res.need_review ? 'inventoried' : 'completed'
    if (res.need_review) {
      loadReviewData()
    } else {
      router.push('/done')
    }
  } catch (e) { /* handled */ }
}

async function loadReviewData() {
  try {
    const res = await api.get(`/mobile/${orgCode}/register/${info.value.task_id}/room/${info.value.room_id}/review-data`)
    reviewRegisterBy.value = res.register_by || ''
    reviewRecords.value = res.records || []
    reviewerName.value = ''
    reviewerVerified.value = false
    showReview.value = true
  } catch (e) {
    showToast('加载复核数据失败')
  }
}

async function submitReview(action) {
  const name = cleanName(reviewerName.value)
  if (!name) return showToast('请输入复核人姓名')
  if (name === cleanName(reviewRegisterBy.value)) return showToast('复核人必须与建档人不同')

  submittingReview.value = true
  try {
    const fd = new FormData()
    fd.append('reviewer_name', name)
    fd.append('action', action)
    if (action === 'reject') fd.append('reject_reason', rejectReasonInput.value || '')
    await api.post(
      `/mobile/${orgCode}/register/${info.value.task_id}/room/${info.value.room_id}/submit-review`,
      fd, { headers: { 'Content-Type': 'multipart/form-data' } }
    )
    if (action === 'reject') {
      showSuccessToast('已驳回')
      showRejectDialog.value = false
      showReview.value = false
      rejectReasonInput.value = ''
      loadRoomStatus()
      loadSubmitted()
    } else {
      showReview.value = false
      router.push('/done')
    }
  } catch (e) { /* handled */ }
  submittingReview.value = false
}

onMounted(() => {
  const saved = sessionStorage.getItem('m_employee_name')
  if (saved) employeeName.value = saved
  loadCategories()
  loadSubmitted()
  loadRoomStatus().then(() => {
    if (!employeeName.value) {
      nameInput.value = ''
      showNameDialog.value = true
    }
    // If room is awaiting review, auto-show review panel
    if (roomStatus.value === 'inventoried' && needReview.value) {
      loadReviewData()
    }
  })
})

const nameVerifying = ref(false)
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

function onNameConfirm() {}

async function beforeNameClose(action) {
  if (action === 'confirm') {
    const name = cleanName(nameInput.value)
    if (!name) { showToast('请输入姓名'); return false }
    nameVerifying.value = true
    try {
      const fd = new FormData()
      fd.append('name', name)
      await api.post(`/mobile/${orgCode}/verify-name`, fd)
      employeeName.value = name
      sessionStorage.setItem('m_employee_name', name)
      nameVerifying.value = false
      return true
    } catch (e) {
      nameVerifying.value = false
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
.register-page { min-height: 100vh; background: #f7f8fa; }
.info-bar { display: flex; align-items: center; gap: 12px; padding: 12px 16px; background: #fff; flex-wrap: wrap; }
.employee-tag {
  display: flex; align-items: center; gap: 4px;
  padding: 4px 10px; background: #e8f4ff; border-radius: 20px;
  font-size: 13px; color: #1989fa; cursor: pointer;
}
.photo-section { padding: 16px; }
.section-label { font-size: 14px; color: #969799; margin-bottom: 8px; }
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
.name-suggestions, .reviewer-suggestions {
  display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px;
}
.reviewer-suggestions { padding: 8px 16px; margin: 0 16px; }
.suggestion-item {
  padding: 6px 14px; background: #e8f4ff; border-radius: 16px;
  font-size: 14px; color: #1989fa; cursor: pointer;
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
.photo-compare { display: flex; gap: 20px; justify-content: center; }
.photo-item { text-align: center; }
.photo-label { font-size: 13px; color: #969799; margin-bottom: 8px; }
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
.popup-scroll {
  padding: 20px 16px;
  overflow-y: auto;
  max-height: calc(90vh - 40px);
  -webkit-overflow-scrolling: touch;
}
</style>
