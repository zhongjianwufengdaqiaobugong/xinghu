<template>
  <div class="assessment-page">
    <!-- 顶部导航 -->
    <van-nav-bar v-if="phase !== 'interactive'"
      :title="navTitle" left-arrow @click-left="goBack" />

    <div v-if="loading" style="padding:40px 0;text-align:center">
      <van-loading size="24px">加载评估题目...</van-loading>
    </div>

    <!-- ===== 阶段: 评估人观察 ===== -->
    <template v-else-if="phase === 'observer'">
      <!-- 家访记录提示 -->
      <div v-if="familySummary && Object.keys(familySummary).length > 0" class="family-hint">
        <div class="family-hint-title"><van-icon name="warning-o" color="#ff976a" /> 家访记录提示</div>
        <div v-for="(v, k) in familySummary" :key="k" class="family-hint-row">
          <b>{{ familyFieldLabel(k) }}:</b> {{ v }}
        </div>
      </div>

      <!-- 阶段说明 -->
      <div class="phase-banner" :class="round === 'core' ? 'observer-banner' : 'extended-banner'">
        <div class="phase-badge">{{ round === 'core' ? '核心评估' : '补充评估' }}</div>
        <div class="phase-info">
          <div class="phase-title">评估人观察</div>
          <div class="phase-desc">
            {{ round === 'core' ? '核心筛查题，请务必完成' : '补充观察题，完善评估精度' }}
            ({{ currentObserverItemCount }}题)
          </div>
        </div>
      </div>

      <!-- 评估进度 -->
      <div class="progress-bar">
        <span class="progress-text">已完成 {{ currentObserverAnsweredCount }} / {{ currentObserverItemCount }} 题</span>
        <van-progress :percentage="currentObserverPercent" stroke-width="6" />
      </div>

      <!-- 按维度分组展示观察题 -->
      <div v-for="(dim, dIdx) in currentObserverDims" :key="dim.dimension_id" class="dim-section">
        <div class="dim-header" :class="dim.category">
          <van-tag :type="dim.category === 'risk' ? 'danger' : 'success'" size="medium">
            {{ dim.category === 'risk' ? '风险' : '韧性' }}
          </van-tag>
          <span class="dim-title">{{ dim.dimension_name }}</span>
          <span class="dim-progress" :class="{ clickable: getDimAnswered(dim) < dim.items.length }"
            @click="scrollToDimUnanswered(dim)">
            {{ getDimAnswered(dim) }}/{{ dim.items.length }}
          </span>
        </div>
        <div v-if="dim.description" class="dim-desc">{{ dim.description }}</div>

        <div v-for="(item, iIdx) in dim.items" :key="item.id" :id="'q-' + item.id"
          class="question-card" :class="{ unanswered: answers[item.id] === undefined }">
          <div class="question-text">
            <span class="q-num">{{ getGlobalIndex(dIdx, iIdx) }}.</span>
            {{ item.question }}
            <van-tag v-if="item.is_reverse" size="mini" type="warning" style="margin-left:4px">反向</van-tag>
          </div>
          <div v-if="item.description" class="question-desc">{{ item.description }}</div>
          <div class="score-selector">
            <div v-for="s in getScoreRange(item)" :key="s"
              class="score-btn" :class="{ active: answers[item.id] === s }" @click="setScore(item.id, s)">
              <span class="score-num">{{ s }}</span>
              <span class="score-label" v-if="item.score_labels && item.score_labels[String(s)]">
                {{ item.score_labels[String(s)] }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- 备注（仅核心轮显示） -->
      <van-cell-group v-if="round === 'core'" inset style="margin:12px 16px">
        <van-field v-model="notes" label="备注" type="textarea" rows="2" placeholder="补充说明（选填）" />
      </van-cell-group>

      <!-- 操作按钮 -->
      <div style="padding:16px;display:flex;flex-direction:column;gap:10px">
        <van-button v-if="currentObserverAnsweredCount > 0 && currentObserverAnsweredCount < currentObserverItemCount"
          plain type="warning" block round size="small" @click="scrollToNextUnanswered">
          定位未答题 (剩余 {{ currentObserverItemCount - currentObserverAnsweredCount }} 题)
        </van-button>

        <!-- 有互动题时进入下一阶段 -->
        <van-button v-if="currentInteractiveItems.length > 0" type="primary" block round size="large"
          :disabled="currentObserverAnsweredCount === 0" @click="enterTransition">
          下一步: 孩子互动问答 ({{ currentInteractiveItems.length }}题)
        </van-button>
        <!-- 无互动题时 -->
        <van-button v-else type="primary" block round size="large" :loading="submitting"
          :disabled="currentObserverAnsweredCount === 0"
          @click="round === 'core' ? enterDecision() : submitAssessment()">
          {{ round === 'core' ? '完成核心观察' : '提交评估' }}
        </van-button>
      </div>
      <div style="height:20px"></div>
    </template>

    <!-- ===== 过渡页: 准备互动 ===== -->
    <template v-else-if="phase === 'transition'">
      <div class="transition-screen">
        <div class="transition-emoji">🎮</div>
        <div class="transition-title">接下来，轮到你了！</div>
        <div class="transition-desc">
          请把手机交给 <b>{{ studentName || '小朋友' }}</b>
          <br>接下来的问题会用表情来回答，很简单哦！
        </div>
        <div class="transition-preview">
          <span class="preview-emoji">😄</span>
          <span class="preview-emoji">😊</span>
          <span class="preview-emoji">😐</span>
          <span class="preview-emoji">😟</span>
          <span class="preview-emoji">😢</span>
        </div>
        <div class="transition-count">一共 {{ currentInteractiveItems.length }} 道小题</div>
        <van-button type="primary" block round size="large" @click="startInteractive"
          style="margin-top:24px">
          开始吧！
        </van-button>
        <van-button plain type="default" block round size="small" @click="skipInteractive"
          style="margin-top:12px">
          跳过互动，{{ round === 'core' ? '进入核心评估结果' : '直接提交' }}
        </van-button>
      </div>
    </template>

    <!-- ===== 孩子互动 (游戏化全屏) ===== -->
    <InteractiveAssessment v-else-if="phase === 'interactive'"
      :items="currentInteractiveItems" :student-name="studentName"
      @complete="onInteractiveComplete" @quit="onInteractiveQuit" />

    <!-- ===== 决策页: 核心完成 ===== -->
    <template v-else-if="phase === 'decision'">
      <div class="decision-screen">
        <div class="decision-icon">✅</div>
        <div class="decision-title">核心评估已完成！</div>
        <div class="decision-stats">
          <div class="stat-chip">
            <span class="stat-num">{{ coreAnsweredCount }}</span>
            <span class="stat-label">/ {{ coreItemCount }} 核心题</span>
          </div>
        </div>
        <div class="decision-desc">
          核心题目已足够进行初步风险筛查。
          <br>如果孩子配合，继续完成剩余 <b>{{ extendedTotalCount }}</b> 道补充题可获得更精准的评估结果。
        </div>

        <van-button type="primary" block round size="large" @click="startExtended"
          style="margin-top:24px" v-if="extendedTotalCount > 0">
          继续完整评估 ({{ extendedTotalCount }} 题)
        </van-button>
        <van-button :plain="extendedTotalCount > 0" :type="extendedTotalCount > 0 ? 'default' : 'primary'"
          block round size="large" :loading="submitting"
          @click="submitAssessment('core_only')" style="margin-top:12px">
          提交核心评估结果
        </van-button>
      </div>
    </template>

    <!-- ===== 结果弹窗 ===== -->
    <van-popup v-model:show="showResult" position="center" round :close-on-click-overlay="false" style="width:85%;padding:24px">
      <div class="result-content" v-if="result">
        <!-- 数据不足提示 -->
        <template v-if="!result.is_score_valid">
          <div class="result-icon" style="color:#969799">
            <van-icon name="info-o" size="48" />
          </div>
          <div class="result-level" style="color:#969799">评估数据不足</div>
          <div style="font-size:13px;color:#969799;margin-bottom:16px;line-height:1.6">
            核心题完成 {{ result.core_answered }}/{{ result.core_total }}，
            未达到最低评估标准。已保存作答记录，建议下次补充完成。
          </div>
        </template>
        <!-- 正常结果 -->
        <template v-else>
          <div class="result-icon" :style="{ color: resultColor }">
            <van-icon :name="resultIcon" size="48" />
          </div>
          <div class="result-level" :style="{ color: resultColor }">{{ resultText }}</div>
          <div v-if="result.completion_mode === 'core_only'" class="core-label">基于核心题目的快速筛查</div>
          <div class="result-scores">
            <div class="score-item">
              <span class="score-val">{{ result.risk_score }}</span>
              <span class="score-name">安全分</span>
            </div>
            <div class="score-item">
              <span class="score-val">{{ result.protective_score }}</span>
              <span class="score-name">韧性分</span>
            </div>
            <div class="score-item">
              <span class="score-val">{{ result.composite_score }}</span>
              <span class="score-name">综合分</span>
            </div>
          </div>
        </template>
        <div v-if="result.ai_suggestion" class="ai-suggestion">
          <div class="ai-title"><van-icon name="star-o" color="#1989fa" /> AI 干预建议</div>
          <div class="ai-text">{{ result.ai_suggestion }}</div>
        </div>
        <van-button type="primary" block round style="margin-top:20px" @click="onResultClose">确认</van-button>
      </div>
    </van-popup>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast as _showToast, showConfirmDialog } from 'vant'
import api from '../api'
import InteractiveAssessment from './InteractiveAssessment.vue'

function showToast(msg) { _showToast({ message: msg, position: 'top', duration: 3000, className: 'error-toast' }) }

const route = useRoute()
const router = useRouter()
const orgCode = route.params.orgCode
const assetId = parseInt(route.params.assetId)
const taskId = route.query.taskId ? parseInt(route.query.taskId) : null
const assessorName = route.query.assessor || sessionStorage.getItem('m_employee_name') || ''
const studentName = route.query.name || ''
const assessmentType = taskId ? 'home_visit' : 'standalone'

const loading = ref(false)
const submitting = ref(false)
const allDimensions = ref([])
const answers = reactive({})
const notes = ref('')
const showResult = ref(false)
const result = ref(null)
const familySummary = ref(null)

// 双层状态: round + phase
const round = ref('core')       // 'core' | 'extended'
const phase = ref('observer')   // 'observer' | 'transition' | 'interactive' | 'decision' | 'done'

// ===== 按 round + source 拆分题目 =====

function filterDimsByRoundAndSource(targetRound, targetSource) {
  const isCore = targetRound === 'core' ? 1 : 0
  return allDimensions.value.map(d => ({
    ...d,
    items: d.items.filter(i => {
      const itemIsCore = (i.is_core || 0) === 1
      const matchRound = targetRound === 'core' ? itemIsCore : !itemIsCore
      return matchRound && (i.source || 'observer') === targetSource
    })
  })).filter(d => d.items.length > 0)
}

function filterItemsByRoundAndSource(targetRound, targetSource) {
  const list = []
  for (const d of allDimensions.value) {
    for (const item of d.items) {
      const itemIsCore = (item.is_core || 0) === 1
      const matchRound = targetRound === 'core' ? itemIsCore : !itemIsCore
      if (matchRound && item.source === targetSource) {
        list.push({ ...item, dimension_name: d.dimension_name, category: d.category })
      }
    }
  }
  return list
}

// 当前轮的观察题维度列表
const currentObserverDims = computed(() => filterDimsByRoundAndSource(round.value, 'observer'))
// 当前轮的互动题列表（展平）
const currentInteractiveItems = computed(() => filterItemsByRoundAndSource(round.value, 'interactive'))

const currentObserverItemCount = computed(() => currentObserverDims.value.reduce((s, d) => s + d.items.length, 0))
const currentObserverAnsweredCount = computed(() => {
  let count = 0
  for (const d of currentObserverDims.value) {
    for (const i of d.items) {
      if (answers[i.id] !== undefined) count++
    }
  }
  return count
})
const currentObserverPercent = computed(() => currentObserverItemCount.value > 0 ? Math.round(currentObserverAnsweredCount.value / currentObserverItemCount.value * 100) : 0)

// 全部题目数
const totalAllItems = computed(() => allDimensions.value.reduce((s, d) => s + d.items.length, 0))

// 核心题统计
const coreItemCount = computed(() => {
  let n = 0
  allDimensions.value.forEach(d => d.items.forEach(i => { if (i.is_core) n++ }))
  return n
})
const coreAnsweredCount = computed(() => {
  let n = 0
  allDimensions.value.forEach(d => d.items.forEach(i => { if (i.is_core && answers[i.id] !== undefined) n++ }))
  return n
})

// 扩展题总数
const extendedTotalCount = computed(() => totalAllItems.value - coreItemCount.value)

const navTitle = computed(() => {
  if (phase.value === 'observer') {
    const prefix = round.value === 'core' ? '核心评估' : '补充评估'
    return studentName ? `${prefix}: ${studentName}` : prefix
  }
  if (phase.value === 'decision') return '核心评估完成'
  return '学生评估'
})

const resultColor = computed(() => {
  if (!result.value) return '#999'
  return { low: '#07c160', medium: '#ff976a', high: '#ee0a24', critical: '#c62828' }[result.value.risk_level] || '#999'
})
const resultText = computed(() => {
  if (!result.value) return ''
  return { low: '低风险', medium: '中风险', high: '高风险', critical: '极高风险' }[result.value.risk_level] || '未知'
})
const resultIcon = computed(() => {
  if (!result.value) return 'info-o'
  return { low: 'checked', medium: 'warning-o', high: 'close', critical: 'close' }[result.value.risk_level] || 'info-o'
})

function getScoreRange(item) {
  const range = []
  for (let i = item.score_min; i <= item.score_max; i++) range.push(i)
  return range
}

function setScore(itemId, score) { answers[itemId] = score }

function getDimAnswered(dim) { return dim.items.filter(i => answers[i.id] !== undefined).length }

function getGlobalIndex(dIdx, iIdx) {
  let idx = 0
  for (let d = 0; d < dIdx; d++) idx += currentObserverDims.value[d].items.length
  return idx + iIdx + 1
}

function goBack() {
  if (phase.value === 'transition') { phase.value = 'observer'; return }
  if (phase.value === 'decision') { phase.value = 'observer'; return }
  if (round.value === 'extended' && phase.value === 'observer') {
    // 从扩展轮回到决策页
    phase.value = 'decision'
    round.value = 'core'
    return
  }
  router.back()
}

function scrollToNextUnanswered() {
  for (const dim of currentObserverDims.value) {
    const item = dim.items.find(i => answers[i.id] === undefined)
    if (item) {
      document.getElementById('q-' + item.id)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      return
    }
  }
}

function scrollToDimUnanswered(dim) {
  const item = dim.items.find(i => answers[i.id] === undefined)
  if (item) document.getElementById('q-' + item.id)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

// 进入过渡页
function enterTransition() {
  if (currentObserverAnsweredCount.value === 0) return showToast('请至少回答1道观察题')
  phase.value = 'transition'
  window.scrollTo(0, 0)
}

// 开始互动
function startInteractive() { phase.value = 'interactive' }

// 跳过互动
async function skipInteractive() {
  try {
    await showConfirmDialog({
      title: '确认跳过',
      message: round.value === 'core'
        ? `跳过互动问答后，将缺少 ${currentInteractiveItems.value.length} 道核心题，可能影响评估结果的准确性。`
        : '跳过互动问答后，仅提交已完成的数据。'
    })
  } catch { return }
  if (round.value === 'core') {
    enterDecision()
  } else {
    await submitAssessment()
  }
}

// 互动完成回调
function onInteractiveComplete(interactiveAnswers) {
  for (const [itemId, score] of Object.entries(interactiveAnswers)) {
    answers[itemId] = score
  }
  if (round.value === 'core') {
    enterDecision()
  } else {
    submitAssessment()
  }
}

// 互动中途退出
function onInteractiveQuit(partialAnswers) {
  for (const [itemId, score] of Object.entries(partialAnswers)) {
    answers[itemId] = score
  }
  phase.value = 'transition'
}

// 进入决策页
function enterDecision() {
  phase.value = 'decision'
  window.scrollTo(0, 0)
}

// 开始扩展轮
function startExtended() {
  round.value = 'extended'
  phase.value = 'observer'
  window.scrollTo(0, 0)
}

async function loadItems() {
  loading.value = true
  try {
    allDimensions.value = await api.get(`/assessment/${orgCode}/mobile/items`)
  } finally { loading.value = false }
}

async function submitAssessment(mode) {
  const answeredKeys = Object.keys(answers)
  if (answeredKeys.length === 0) return showToast('请至少回答1道题目')
  if (!assessorName) return showToast('无法获取评估人信息')

  submitting.value = true
  try {
    const answersList = answeredKeys.map(itemId => ({
      item_id: parseInt(itemId), score: answers[itemId]
    }))
    const payload = {
      asset_id: assetId,
      task_id: taskId,
      assessor_name: assessorName,
      assessment_type: assessmentType,
      answers: answersList,
      notes: notes.value || null,
      total_items: totalAllItems.value,
      completion_mode: mode || (round.value === 'core' ? 'core_only' : 'full'),
    }
    const res = await api.post(`/assessment/${orgCode}/mobile/records`, payload)
    result.value = res
    showResult.value = true
    phase.value = 'done'
  } finally { submitting.value = false }
}

function onResultClose() {
  showResult.value = false
  router.back()
}

function familyFieldLabel(k) {
  const map = { family_structure: '家庭结构', economic_status: '经济状况', main_difficulties: '主要困难', caregiver: '照顾者', health_issues: '健康问题', emergencies: '突发变故' }
  return map[k] || k
}

async function loadFamilySummary() {
  try {
    const data = await api.get(`/profile/${orgCode}/mobile/students/${assetId}/family-backgrounds`, { _silent: true })
    const records = data?.records || []
    if (records.length > 0) {
      const latest = records[0]
      const summary = {}
      const fields = ['family_structure', 'economic_status', 'main_difficulties', 'caregiver', 'health_issues', 'emergencies']
      fields.forEach(f => { if (latest[f]) summary[f] = latest[f] })
      if (Object.keys(summary).length > 0) familySummary.value = summary
    }
  } catch { /* ignore */ }
}

onMounted(() => {
  loadItems()
  loadFamilySummary()
})
</script>

<style scoped>
.assessment-page { min-height: 100vh; background: #f7f8fa; padding-bottom: 20px; }
.progress-bar { padding: 12px 16px; background: #fff; margin-bottom: 8px; }
.progress-text { font-size: 13px; color: #969799; margin-bottom: 6px; display: block; }

/* 阶段横幅 */
.phase-banner { display: flex; align-items: center; gap: 12px; padding: 14px 16px; margin: 8px 0; }
.observer-banner { background: linear-gradient(135deg, #e8f4fd 0%, #d4ecfb 100%); }
.extended-banner { background: linear-gradient(135deg, #f0f7e8 0%, #e4f0d8 100%); }
.phase-badge { background: #1989fa; color: #fff; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 12px; white-space: nowrap; }
.extended-banner .phase-badge { background: #07c160; }
.phase-title { font-size: 16px; font-weight: 700; color: #323233; }
.phase-desc { font-size: 12px; color: #646566; margin-top: 2px; }

.dim-section { margin: 8px 0; }
.dim-header { display: flex; align-items: center; gap: 8px; padding: 12px 16px; background: #fff; border-bottom: 1px solid #f5f5f5; }
.dim-title { font-weight: 600; font-size: 15px; color: #323233; flex: 1; }
.dim-progress { font-size: 12px; color: #969799; }
.dim-progress.clickable { color: #ff976a; cursor: pointer; font-weight: 600; }
.dim-desc { padding: 6px 16px 10px; background: #fff; font-size: 12px; color: #969799; }

.question-card { background: #fff; padding: 14px 16px; border-bottom: 1px solid #f5f5f5; transition: border-left 0.2s; }
.question-card.unanswered { border-left: 3px solid #ff976a; }
.question-text { font-size: 14px; color: #323233; line-height: 1.5; }
.q-num { font-weight: 700; color: #1989fa; margin-right: 4px; }
.question-desc { font-size: 12px; color: #969799; margin-top: 4px; }
.score-selector { display: flex; gap: 8px; margin-top: 12px; }
.score-btn {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  min-width: 0; padding: 8px 4px; border: 2px solid #ebedf0; border-radius: 8px;
  cursor: pointer; transition: all 0.15s; flex: 1 1 0;
}
.score-btn.active { border-color: #1989fa; background: #e8f4ff; }
.score-num { font-size: 16px; font-weight: 700; color: #323233; }
.score-btn.active .score-num { color: #1989fa; }
.score-label { font-size: 10px; color: #969799; margin-top: 2px; text-align: center; }

/* 过渡页 */
.transition-screen {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  min-height: calc(100vh - 46px); padding: 32px 24px; text-align: center;
}
.transition-emoji { font-size: 72px; margin-bottom: 16px; animation: bounce 1s ease infinite; }
@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-12px); }
}
.transition-title { font-size: 24px; font-weight: 700; color: #323233; margin-bottom: 12px; }
.transition-desc { font-size: 15px; color: #646566; line-height: 1.6; margin-bottom: 20px; }
.transition-preview { display: flex; gap: 16px; justify-content: center; margin-bottom: 12px; }
.preview-emoji { font-size: 32px; }
.transition-count { font-size: 14px; color: #969799; }

/* 决策页 */
.decision-screen {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  min-height: calc(100vh - 46px); padding: 32px 24px; text-align: center;
}
.decision-icon { font-size: 72px; margin-bottom: 12px; }
.decision-title { font-size: 24px; font-weight: 700; color: #323233; margin-bottom: 16px; }
.decision-stats { display: flex; gap: 12px; margin-bottom: 16px; }
.stat-chip {
  display: flex; align-items: baseline; gap: 4px;
  background: #e8f4ff; padding: 8px 16px; border-radius: 20px;
}
.stat-num { font-size: 28px; font-weight: 700; color: #1989fa; }
.stat-label { font-size: 14px; color: #646566; }
.decision-desc { font-size: 15px; color: #646566; line-height: 1.7; margin-bottom: 8px; }

/* 结果弹窗 */
.result-content { text-align: center; }
.result-icon { margin-bottom: 12px; }
.result-level { font-size: 22px; font-weight: 700; margin-bottom: 16px; }
.core-label { font-size: 12px; color: #969799; background: #f7f8fa; padding: 4px 12px; border-radius: 12px; display: inline-block; margin-bottom: 12px; }
.result-scores { display: flex; justify-content: space-around; }
.score-item { display: flex; flex-direction: column; align-items: center; }
.score-val { font-size: 24px; font-weight: 700; }
.score-name { font-size: 12px; color: #969799; margin-top: 4px; }

.family-hint { margin: 8px 16px; background: #fffbe8; border: 1px solid #fff0c7; border-radius: 8px; padding: 12px 14px; }
.family-hint-title { font-size: 14px; font-weight: 600; color: #ff976a; margin-bottom: 8px; }
.family-hint-row { font-size: 13px; color: #646566; line-height: 1.6; }
.family-hint-row b { color: #323233; }

.ai-suggestion { margin-top: 16px; text-align: left; }
.ai-title { font-size: 13px; font-weight: 600; color: #1989fa; margin-bottom: 6px; }
.ai-text { font-size: 13px; color: #646566; background: #f0f7ff; padding: 10px 12px; border-radius: 8px; white-space: pre-wrap; line-height: 1.6; }
</style>
