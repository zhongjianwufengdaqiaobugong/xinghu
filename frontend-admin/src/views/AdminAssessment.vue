<template>
  <div class="admin-assessment">
    <!-- 顶部信息 -->
    <el-page-header @back="$router.back()" style="margin-bottom:20px">
      <template #content>
        <span style="font-size:16px;font-weight:600">为 {{ studentName }} 发起评估</span>
      </template>
    </el-page-header>

    <div v-loading="loading" element-loading-text="加载评估题目...">
      <!-- 家访记录摘要提示 -->
      <el-card v-if="familySummary && Object.keys(familySummary).length > 0" shadow="hover" class="family-hint-card">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
          <el-icon color="#e6a23c"><WarningFilled /></el-icon>
          <span style="font-weight:600;font-size:14px;color:#e6a23c">家访记录提示（请结合以下信息评估）</span>
        </div>
        <div class="family-hint-grid">
          <div v-for="(v, k) in familySummary" :key="k" class="family-hint-item">
            <span class="family-hint-label">{{ familyFieldLabel(k) }}:</span> {{ v }}
          </div>
        </div>
      </el-card>

      <!-- 评估进度 -->
      <el-card shadow="hover" class="progress-card" v-if="dimensions.length > 0">
        <div style="display:flex;align-items:center;gap:16px">
          <el-progress :percentage="progressPercent" :stroke-width="10" style="flex:1" />
          <span style="font-size:15px;color:#909399;white-space:nowrap">
            已完成 {{ answeredCount }} / {{ totalItems }} 题
          </span>
          <el-button v-if="answeredCount > 0 && answeredCount < totalItems"
            type="warning" text size="small" @click="scrollToNextUnanswered">
            定位未答题
          </el-button>
        </div>
      </el-card>

      <!-- 按维度分组 -->
      <div v-for="(dim, dIdx) in dimensions" :key="dim.dimension_id" class="dim-section">
        <el-card shadow="hover" class="dim-card">
          <template #header>
            <div class="dim-header">
              <el-tag :type="dim.category === 'risk' ? 'danger' : 'success'" effect="dark" round>
                {{ dim.category === 'risk' ? '风险因素' : '韧性因素' }}
              </el-tag>
              <span class="dim-title">{{ dim.dimension_name }}</span>
              <span class="dim-progress-text" :class="{ clickable: getDimAnswered(dim) < dim.items.length }"
                @click="scrollToDimUnanswered(dim)">
                {{ getDimAnswered(dim) }}/{{ dim.items.length }}
              </span>
            </div>
            <div v-if="dim.description" class="dim-desc">{{ dim.description }}</div>
          </template>

          <div v-for="(item, iIdx) in dim.items" :key="item.id" :id="'q-' + item.id"
            class="question-row" :class="{ unanswered: answers[item.id] === undefined || answers[item.id] === null }">
            <div class="question-info">
              <span class="q-index">{{ getGlobalIndex(dIdx, iIdx) }}.</span>
              <span class="q-text">{{ item.question }}</span>
              <el-tag v-if="item.is_reverse" size="small" type="warning" style="margin-left:6px;flex-shrink:0">反向</el-tag>
            </div>
            <div v-if="item.description" class="q-desc">{{ item.description }}</div>
            <div class="score-options">
              <el-radio-group v-model="answers[item.id]" size="default">
                <el-radio-button v-for="s in getScoreRange(item)" :key="s" :value="s">
                  <span>{{ s }}</span>
                  <span v-if="item.score_labels && item.score_labels[String(s)]" class="score-label-text">
                    {{ item.score_labels[String(s)] }}
                  </span>
                </el-radio-button>
              </el-radio-group>
            </div>
          </div>
        </el-card>
      </div>

      <!-- 备注和提交 -->
      <el-card shadow="hover" class="submit-card" v-if="dimensions.length > 0">
        <el-form label-width="60px">
          <el-form-item label="备注">
            <el-input v-model="notes" type="textarea" :rows="2" placeholder="补充说明（选填）" />
          </el-form-item>
        </el-form>
        <div style="text-align:center;margin-top:16px">
          <el-button type="primary" size="large" :loading="submitting" :disabled="answeredCount === 0"
            @click="submitAssessment" style="width:240px;border-radius:20px">
            {{ answeredCount === 0 ? '请至少回答1题' : answeredCount < totalItems ? `提交评估（已答 ${answeredCount}/${totalItems} 题）` : '提交评估' }}
          </el-button>
        </div>
      </el-card>
    </div>

    <!-- 结果弹窗 -->
    <el-dialog v-model="showResult" title="评估完成" width="420px" :close-on-click-modal="false" center>
      <div class="result-body" v-if="result">
        <div class="result-level" :style="{ color: resultColor }">
          <el-icon :size="48"><component :is="resultIcon" /></el-icon>
          <div style="font-size:22px;font-weight:700;margin-top:8px">{{ resultText }}</div>
        </div>
        <el-row :gutter="20" style="margin-top:24px">
          <el-col :span="8" class="result-score-col">
            <div class="result-score">{{ result.risk_score }}</div>
            <div class="result-label">安全分</div>
          </el-col>
          <el-col :span="8" class="result-score-col">
            <div class="result-score">{{ result.protective_score }}</div>
            <div class="result-label">韧性分</div>
          </el-col>
          <el-col :span="8" class="result-score-col">
            <div class="result-score" :style="{ color: barColor(result.composite_score) }">{{ result.composite_score }}</div>
            <div class="result-label">综合分</div>
          </el-col>
        </el-row>
        <!-- AI 干预建议 -->
        <div v-if="result.ai_suggestion" style="margin-top:20px;text-align:left">
          <div style="font-size:15px;font-weight:600;color:#409eff;margin-bottom:8px;display:flex;align-items:center;gap:4px">
            <el-icon><MagicStick /></el-icon> AI 干预建议
          </div>
          <div style="font-size:15px;color:#606266;background:#f0f7ff;padding:12px 16px;border-radius:8px;white-space:pre-wrap;line-height:1.6">{{ result.ai_suggestion }}</div>
        </div>
      </div>
      <template #footer>
        <el-button @click="goToArchive">查看成长档案</el-button>
        <el-button type="primary" @click="goBack">返回学生台账</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { ElMessage, ElMessageBox } from 'element-plus'
import api from '../api'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const oc = userStore.orgCode
const assetId = parseInt(route.params.assetId)
const studentName = route.query.name || `学生#${assetId}`

const loading = ref(false)
const submitting = ref(false)
const dimensions = ref([])
const answers = reactive({})
const notes = ref('')
const showResult = ref(false)
const result = ref(null)
const familySummary = ref(null)

const totalItems = computed(() => dimensions.value.reduce((sum, d) => sum + d.items.length, 0))
const answeredCount = computed(() => Object.keys(answers).filter(k => answers[k] !== undefined && answers[k] !== null).length)
const progressPercent = computed(() => totalItems.value > 0 ? Math.round(answeredCount.value / totalItems.value * 100) : 0)

const resultColor = computed(() => {
  if (!result.value) return '#909399'
  return { low: '#67c23a', medium: '#e6a23c', high: '#f56c6c', critical: '#c62828' }[result.value.risk_level] || '#909399'
})
const resultText = computed(() => {
  if (!result.value) return ''
  return { low: '低风险', medium: '中风险', high: '高风险', critical: '极高风险' }[result.value.risk_level] || '未知'
})
const resultIcon = computed(() => {
  if (!result.value) return 'InfoFilled'
  return { low: 'CircleCheckFilled', medium: 'WarningFilled', high: 'CircleCloseFilled', critical: 'CircleCloseFilled' }[result.value.risk_level] || 'InfoFilled'
})

function barColor(score) {
  if (score >= 70) return '#67c23a'
  if (score >= 40) return '#e6a23c'
  return '#f56c6c'
}

function getScoreRange(item) {
  const range = []
  for (let i = item.score_min; i <= item.score_max; i++) range.push(i)
  return range
}

function getDimAnswered(dim) {
  return dim.items.filter(i => answers[i.id] !== undefined && answers[i.id] !== null).length
}

function getGlobalIndex(dIdx, iIdx) {
  let idx = 0
  for (let d = 0; d < dIdx; d++) idx += dimensions.value[d].items.length
  return idx + iIdx + 1
}

function scrollToNextUnanswered() {
  for (const dim of dimensions.value) {
    const item = dim.items.find(i => answers[i.id] === undefined || answers[i.id] === null)
    if (item) {
      document.getElementById('q-' + item.id)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      return
    }
  }
}

function scrollToDimUnanswered(dim) {
  const item = dim.items.find(i => answers[i.id] === undefined || answers[i.id] === null)
  if (item) {
    document.getElementById('q-' + item.id)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }
}

async function loadItems() {
  loading.value = true
  try {
    dimensions.value = await api.get(`/assessment/${oc}/mobile/items`)
  } finally { loading.value = false }
}

async function submitAssessment() {
  if (answeredCount.value === 0) {
    return ElMessage.warning('请至少回答1道题目')
  }

  // 部分作答时弹确认
  if (answeredCount.value < totalItems.value) {
    try {
      await ElMessageBox.confirm(
        `已完成 ${answeredCount.value}/${totalItems.value} 题，未回答的题目不纳入评分。确认提交？`,
        '部分题目未作答',
        { confirmButtonText: '确认提交', cancelButtonText: '继续作答', type: 'warning' }
      )
    } catch { return }
  }

  submitting.value = true
  try {
    const answersList = Object.entries(answers)
      .filter(([, v]) => v !== undefined && v !== null)
      .map(([itemId, score]) => ({ item_id: parseInt(itemId), score }))

    const res = await api.post(`/assessment/${oc}/records`, {
      asset_id: assetId,
      task_id: null,
      assessor_name: userStore.userInfo?.username || 'admin',
      assessment_type: 'standalone',
      answers: answersList,
      notes: notes.value || null,
      total_items: totalItems.value,
    })
    result.value = res
    showResult.value = true
    ElMessage.success('评估提交成功')
  } finally { submitting.value = false }
}

function goToArchive() {
  showResult.value = false
  router.push(`/growth-archive/${assetId}`)
}

function goBack() {
  showResult.value = false
  router.push('/assets')
}

function familyFieldLabel(k) {
  const map = { family_structure: '家庭结构', economic_status: '经济状况', main_difficulties: '主要困难', caregiver: '照顾者', health_issues: '健康问题', emergencies: '突发变故', housing: '住房', parents_occupation: '父母职业' }
  return map[k] || k
}

async function loadFamilySummary() {
  try {
    const data = await api.get(`/profile/${oc}/students/${assetId}/family-backgrounds`)
    const records = data.records || []
    if (records.length > 0) {
      const latest = records[0]
      const summary = {}
      const fields = ['family_structure', 'economic_status', 'main_difficulties', 'caregiver', 'health_issues', 'emergencies']
      fields.forEach(f => { if (latest[f]) summary[f] = latest[f] })
      if (Object.keys(summary).length > 0) familySummary.value = summary
    }
  } catch (e) { /* ignore */ }
}

onMounted(() => {
  loadItems()
  loadFamilySummary()
})
</script>

<style scoped>
.admin-assessment { max-width: 960px; margin: 0 auto; }
.progress-card { border-radius: 12px; margin-bottom: 16px; }
.dim-section { margin-bottom: 16px; }
.dim-card { border-radius: 12px; }
.dim-header { display: flex; align-items: center; gap: 10px; }
.dim-title { font-size: 18px; font-weight: 600; color: #303133; flex: 1; }
.dim-progress-text { font-size: 14px; color: #909399; }
.dim-progress-text.clickable { color: #e6a23c; cursor: pointer; font-weight: 600; }
.dim-desc { font-size:15px; color: #909399; margin-top: 6px; }

.question-row { padding: 24px 0; border-bottom: 1px solid #f0f0f0; transition: border-left 0.2s; }
.question-row.unanswered { border-left: 3px solid #e6a23c; padding-left: 12px; }
.question-row:last-child { border-bottom: none; }
.question-info { display: flex; align-items: flex-start; gap: 6px; }
.q-index { font-weight: 700; color: #409eff; flex-shrink: 0; min-width: 32px; font-size: 18px; }
.q-text { font-size: 17px; color: #303133; line-height: 1.7; flex: 1; }
.q-desc { font-size:15px; color: #909399; margin: 6px 0 0 32px; }
.score-options { margin: 16px 0 0 32px; }
.score-label-text { display: block; font-size:15px; color: #909399; line-height: 1.3; margin-top: 2px; }

:deep(.el-radio-button__inner) { padding: 14px 0; min-width: 80px; text-align: center; font-size: 17px; font-weight: 600; }
:deep(.el-radio-group) { display: flex; flex-wrap: nowrap; width: 100%; }
:deep(.el-radio-button) { flex: 1; }
:deep(.el-radio-button__inner) { width: 100%; }

.submit-card { border-radius: 12px; margin-top: 16px; }

.result-body { text-align: center; }
.result-level { display: flex; flex-direction: column; align-items: center; }
.result-score-col { text-align: center; }
.result-score { font-size: 28px; font-weight: 700; }
.result-label { font-size:15px; color: #909399; margin-top: 4px; }

.family-hint-card { border-radius: 12px; margin-bottom: 16px; background: #fdf6ec; border: 1px solid #faecd8; }
.family-hint-grid { display: flex; flex-wrap: wrap; gap: 8px 24px; font-size:15px; color: #606266; }
.family-hint-item { line-height: 1.6; }
.family-hint-label { font-weight: 600; color: #303133; }
</style>
