<template>
  <div class="asset-page">
    <van-nav-bar title="档案查看" />

    <!-- 验证门控：未验证时显示密码表单 -->
    <div v-if="!verified" class="auth-gate">
      <div class="auth-icon">&#x1F512;</div>
      <h2 class="auth-title">档案查看验证</h2>
      <p class="auth-desc">为保护学生隐私，查看档案需输入任务公共密码</p>
      <van-cell-group inset style="margin:20px 16px 0">
        <van-field v-model="authPassword" type="password" label="密码" placeholder="请输入公共密码" clearable @keyup.enter="handleVerify" />
      </van-cell-group>
      <div style="padding:20px 16px">
        <van-button type="primary" block round size="large" :loading="authLoading" @click="handleVerify">验证查看</van-button>
      </div>
      <p class="auth-hint">如需评估、记录或拍照，请通过任务二维码进入</p>
    </div>

    <!-- 验证通过后显示只读档案 -->
    <van-loading v-else-if="loading" size="36px" style="text-align:center;margin-top:60px" />
    <div v-else-if="asset">
      <!-- 只读提示条 -->
      <div class="readonly-banner">只读模式 - 仅供查看档案信息</div>

      <!-- 区域A: 基础信息卡片 -->
      <div class="info-card">
        <div class="info-left">
          <van-image v-if="asset.photo_path" :src="asset.photo_path" width="60" height="60" fit="cover" radius="8"
            @click="showImagePreview({ images: [asset.photo_path] })" />
          <div v-else class="avatar-placeholder">{{ asset.name?.charAt(0) }}</div>
        </div>
        <div class="info-right">
          <div class="info-name">
            {{ asset.name }}
            <van-tag v-if="asset.risk_level" :type="levelType(asset.risk_level)" size="small" style="margin-left:6px">
              {{ levelText(asset.risk_level) }}
            </van-tag>
          </div>
          <div class="info-meta">
            <span v-if="profile?.gender">{{ profile.gender }}</span>
            <span v-if="profile?.age != null">{{ profile.age }}岁</span>
            <span v-if="profile?.grade">{{ profile.grade }}</span>
            <span v-if="asset.room_name || asset.room_number">{{ asset.room_name || asset.room_number }}</span>
          </div>
          <div class="info-meta" v-if="profile?.school_name">{{ profile.school_name }}</div>
        </div>
      </div>

      <!-- 分隔线 -->
      <div class="ref-divider">
        <span>历史档案</span>
      </div>

      <!-- 基本档案摘要（只读，去掉编辑按钮） -->
      <div class="section-title">基本档案</div>
      <van-cell-group inset v-if="hasProfileData">
        <van-cell v-if="profile.residence" title="居住地" :value="profile.residence" />
        <van-cell v-if="profile.is_enrolled" title="在读" :value="profile.is_enrolled" />
        <van-cell v-if="profile.aid_status" title="资助状态" :value="profile.aid_status" />
        <van-cell v-if="profile.personality" title="性格特征" :value="profile.personality" />
        <van-cell v-if="profile.hobbies" title="兴趣爱好" :value="profile.hobbies" />
      </van-cell-group>
      <van-cell-group inset v-else>
        <van-cell title="基本信息" value="未填写" value-class="empty-val" />
      </van-cell-group>

      <!-- 家访记录摘要（只读） -->
      <div class="section-title">家访记录 <span class="section-sub" v-if="familyBgs.length > 0">{{ familyBgs.length }}条记录</span></div>
      <van-cell-group inset v-if="latestBg">
        <van-cell v-if="latestBg.family_structure" title="家庭结构" :value="latestBg.family_structure" />
        <van-cell v-if="latestBg.caregiver" title="照顾者" :value="latestBg.caregiver" />
        <van-cell v-if="latestBg.main_difficulties" title="主要困难" :value="latestBg.main_difficulties" />
        <van-cell v-if="latestBg.economic_status" title="经济情况" :value="latestBg.economic_status" />
        <van-cell v-if="latestBg.visit_date" title="家访日期" :value="latestBg.visit_date" />
        <van-cell v-if="latestBg.recorder_name" title="记录人" :value="latestBg.recorder_name" />
      </van-cell-group>
      <van-cell-group inset v-else>
        <van-cell title="家访记录" value="暂无记录" value-class="empty-val" />
      </van-cell-group>
      <div v-if="familyBgs.length > 1" style="padding:4px 16px 4px">
        <van-button size="small" plain round block @click="showBgHistory = !showBgHistory">
          {{ showBgHistory ? '收起历史' : '查看历史 (' + (familyBgs.length - 1) + '条)' }}
        </van-button>
      </div>

      <!-- 展开的历史记录（只读，去掉编辑按钮） -->
      <div v-if="showBgHistory && familyBgs.length > 1" style="padding:8px 16px 12px">
        <div v-for="bg in familyBgs.slice(1)" :key="bg.id" class="history-card">
          <div class="history-date">{{ bg.visit_date || formatDate(bg.created_at) }} · {{ bg.recorder_name }}</div>
          <div class="history-summary">
            <span v-if="bg.family_structure">家庭结构: {{ bg.family_structure }}</span>
            <span v-if="bg.main_difficulties">困难: {{ bg.main_difficulties }}</span>
          </div>
        </div>
      </div>

      <!-- 评估概览 -->
      <template v-if="growth && growth.has_assessment">
        <div class="section-title">评估概览 <span class="section-sub">已评估 {{ growth.assessment_count }} 次</span></div>
        <div class="score-overview">
          <div class="score-col">
            <div class="score-label">安全分</div>
            <div class="score-val">
              {{ latestScore('risk_total_score') }}
              <span :class="'trend trend-' + trendMeaning(growth.score_trends.risk)">
                {{ trendIcon(growth.score_trends.risk) }}
              </span>
            </div>
          </div>
          <div class="score-col">
            <div class="score-label">韧性分</div>
            <div class="score-val">
              {{ latestScore('protective_total_score') }}
              <span :class="'trend trend-' + trendMeaning(growth.score_trends.protective)">
                {{ trendIcon(growth.score_trends.protective) }}
              </span>
            </div>
          </div>
          <div class="score-col">
            <div class="score-label">综合分</div>
            <div class="score-val">
              {{ latestScore('composite_score') }}
              <span :class="'trend trend-' + trendMeaning(growth.score_trends.composite)">
                {{ trendIcon(growth.score_trends.composite) }}
              </span>
            </div>
          </div>
        </div>

        <!-- 近期评估记录 -->
        <div class="section-title">近期评估记录</div>
        <van-cell-group inset>
          <div v-for="(r, i) in growth.recent_assessments" :key="i" class="record-card">
            <div class="record-header">
              <span class="record-date">{{ formatDate(r.created_at) }}</span>
              <van-tag size="small" plain>{{ r.assessment_type === 'home_visit' ? '家访评估' : '独立评估' }}</van-tag>
              <van-tag size="small" :type="levelType(r.auto_risk_level)">{{ levelText(r.auto_risk_level) }}</van-tag>
            </div>
            <div class="record-scores">
              <span>安全 <b>{{ fmtScore(r.risk_total_score) }}</b></span>
              <span>韧性 <b>{{ fmtScore(r.protective_total_score) }}</b></span>
              <span>综合 <b>{{ fmtScore(r.composite_score) }}</b></span>
            </div>
            <div class="record-assessor">评估人: {{ r.assessor_name }}</div>
          </div>
        </van-cell-group>

        <!-- 最新维度得分 -->
        <template v-if="latestDimScores.length > 0">
          <div class="section-title">最新维度得分</div>
          <van-cell-group inset>
            <div class="dim-chart">
              <div v-for="(group, gi) in dimGroups" :key="gi">
                <div class="dim-group-label">{{ gi === 0 ? '风险因素' : '韧性因素' }}</div>
                <div class="dim-group-desc">{{ gi === 0 ? '反映孩子成长中的潜在风险。分数越高、条形越长，说明风险越低、状况越好。' : '反映孩子应对困难、健康成长的积极资源。分数越高、条形越长，说明支撑力量越充足。' }}</div>
                <div v-for="d in group" :key="d.code" class="dim-row">
                  <span class="dim-name">{{ d.name }}</span>
                  <div class="dim-bar-bg">
                    <div class="dim-bar" :style="{ width: d.score + '%', background: barColor(d.score) }"></div>
                  </div>
                  <span class="dim-score">{{ Math.round(d.score) }}</span>
                </div>
              </div>
              <div class="dim-formula">综合安全分 =（安全分 + 韧性分）÷ 2，所有维度分数越高、条形越长，代表情况越好。</div>
            </div>
          </van-cell-group>
        </template>
      </template>

      <!-- 无评估数据 -->
      <van-empty v-else-if="growth && !growth.has_assessment" description="暂无评估记录" image="search" />

      <!-- 成长照片 -->
      <div class="section-title">成长照片 <span class="section-sub" v-if="photos.length > 0">{{ photos.length }}张</span></div>
      <template v-if="photos.length > 0">
        <div v-if="childPhotos.length > 0">
          <div style="padding:4px 16px;color:#606266;font-size:13px;font-weight:500">孩子近照</div>
          <div class="photo-grid">
            <div v-for="(p, i) in childPhotos" :key="p.id" class="photo-grid-item">
              <van-image :src="p.photo_path" width="100" height="100" fit="cover" radius="6"
                @click="previewPhotosByType('child', i)" />
              <div class="photo-grid-date">{{ p.taken_date || formatDate(p.created_at) }}</div>
            </div>
          </div>
        </div>
        <div v-if="envPhotos.length > 0" style="margin-top:8px">
          <div style="padding:4px 16px;color:#606266;font-size:13px;font-weight:500">居住环境</div>
          <div class="photo-grid">
            <div v-for="(p, i) in envPhotos" :key="p.id" class="photo-grid-item">
              <van-image :src="p.photo_path" width="100" height="100" fit="cover" radius="6"
                @click="previewPhotosByType('environment', i)" />
              <div class="photo-grid-date">{{ p.taken_date || formatDate(p.created_at) }}</div>
            </div>
          </div>
        </div>
      </template>
      <div v-else style="padding:0 16px 8px">
        <van-cell-group inset><van-cell title="成长照片" value="暂无照片" value-class="empty-val" /></van-cell-group>
      </div>

      <div style="padding:16px 16px 32px">
        <p style="text-align:center;color:#969799;font-size:13px">如需评估、记录或拍照，请扫描任务二维码进入</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { showImagePreview, showToast } from 'vant'
import api from '../api'

const route = useRoute()
const orgCode = route.params.orgCode
const assetId = route.params.assetId
const loading = ref(true)
const asset = ref(null)
const growth = ref(null)
const profile = ref(null)
const familyBgs = ref([])
const showBgHistory = ref(false)
const photos = ref([])

// 验证状态
const verified = ref(false)
const authPassword = ref('')
const authLoading = ref(false)

// 检查是否已通过验证（sessionStorage 记录，同一会话内有效）
function checkVerified() {
  const key = `archive_verified_${orgCode}`
  return sessionStorage.getItem(key) === '1'
}

async function handleVerify() {
  if (!authPassword.value.trim()) {
    return showToast({ message: '请输入密码', position: 'top' })
  }
  authLoading.value = true
  try {
    await api.post(`/mobile/${orgCode}/archive-verify`, { password: authPassword.value })
    sessionStorage.setItem(`archive_verified_${orgCode}`, '1')
    verified.value = true
    loadData()
  } catch (e) {
    // 后端返回 401 时 interceptor 会弹 toast
  }
  authLoading.value = false
}

const hasProfileData = computed(() => {
  if (!profile.value) return false
  const fields = ['gender', 'birth_date', 'grade', 'school_name', 'residence', 'aid_status']
  return fields.some(f => profile.value[f])
})

const latestBg = computed(() => familyBgs.value.length > 0 ? familyBgs.value[0] : null)

async function loadData() {
  try {
    const [assetData, growthData, profileData, bgData, photoData] = await Promise.allSettled([
      api.get(`/mobile/${orgCode}/assets/${assetId}/scan`),
      api.get(`/assessment/${orgCode}/mobile/students/${assetId}/growth-summary`, { _silent: true }),
      api.get(`/profile/${orgCode}/mobile/students/${assetId}/profile`, { _silent: true }),
      api.get(`/profile/${orgCode}/mobile/students/${assetId}/family-backgrounds`, { _silent: true }),
      api.get(`/profile/${orgCode}/mobile/students/${assetId}/photos`, { _silent: true }),
    ])
    if (assetData.status === 'fulfilled') asset.value = assetData.value
    if (growthData.status === 'fulfilled') growth.value = growthData.value
    if (profileData.status === 'fulfilled') profile.value = profileData.value
    if (bgData.status === 'fulfilled') familyBgs.value = bgData.value?.records || []
    if (photoData.status === 'fulfilled') photos.value = photoData.value || []
  } catch (e) { /* handled */ }
  loading.value = false
}

// 风险等级
function levelText(lv) {
  return { low: '低风险', medium: '中风险', high: '高风险', critical: '极高风险' }[lv] || '未知'
}
function levelType(lv) {
  return { low: 'success', medium: 'warning', high: 'danger', critical: 'danger' }[lv] || 'default'
}

// 趋势
function trendIcon(t) {
  return { up: '\u2191', down: '\u2193', stable: '\u2014' }[t] || '\u2014'
}
function trendMeaning(t) {
  // 统一方向后，所有分数越高越好，上升=好事
  if (t === 'stable') return 'neutral'
  return t === 'up' ? 'good' : 'bad'
}

// 分数格式化
function fmtScore(v) { return v != null ? Math.round(v * 10) / 10 : '-' }
function latestScore(field) {
  const r = growth.value?.recent_assessments?.[0]
  return r ? fmtScore(r[field]) : '-'
}

// 日期格式化
function formatDate(d) {
  if (!d) return '-'
  return d.slice(0, 10)
}

// 风险维度改为正面名称展示
const riskPositiveNames = {
  family_environment: '家庭环境',
  academic: '学业状况',
  behavior: '行为表现',
  mental_health: '心理健康',
  peer: '同伴关系',
  economic: '经济状况',
}
function barColor(score) {
  if (score >= 70) return '#67c23a'
  if (score >= 40) return '#e6a23c'
  return '#f56c6c'
}

// 最新维度得分 — 后端已统一方向（越高越好），前端直接使用
const latestDimScores = computed(() => {
  const r = growth.value?.recent_assessments?.[0]
  if (!r?.dimension_scores) return []
  const meta = growth.value.dimension_meta || {}
  return Object.entries(r.dimension_scores).map(([code, score]) => {
    const cat = meta[code]?.category || 'risk'
    const name = (cat === 'risk' && riskPositiveNames[code]) ? riskPositiveNames[code] : (meta[code]?.name || code)
    return { code, score, name, category: cat }
  })
})

const dimGroups = computed(() => {
  const risk = latestDimScores.value.filter(d => d.category === 'risk')
  const protective = latestDimScores.value.filter(d => d.category === 'protective')
  return [risk, protective].filter(g => g.length > 0)
})

// 照片按类型分组
const childPhotos = computed(() => photos.value.filter(p => (p.photo_type || 'child') === 'child'))
const envPhotos = computed(() => photos.value.filter(p => p.photo_type === 'environment'))

// 照片预览
function previewPhotosByType(type, startIdx) {
  const list = type === 'environment' ? envPhotos.value : childPhotos.value
  const images = list.map(p => p.photo_path)
  showImagePreview({ images, startPosition: startIdx })
}

onMounted(() => {
  if (checkVerified()) {
    verified.value = true
    loadData()
  }
})
</script>

<style scoped>
.asset-page { min-height: 100vh; background: #f7f8fa; padding-bottom: 20px; }

/* 验证门控 */
.auth-gate { text-align: center; padding: 60px 16px 0; }
.auth-icon { font-size: 48px; margin-bottom: 16px; }
.auth-title { font-size: 20px; font-weight: 700; color: #323233; margin-bottom: 8px; }
.auth-desc { font-size: 14px; color: #969799; line-height: 1.5; padding: 0 20px; }
.auth-hint { font-size: 12px; color: #c0c4cc; margin-top: 20px; }

/* 只读提示条 */
.readonly-banner { background: #ecf5ff; color: #409eff; text-align: center; padding: 6px; font-size: 12px; }

/* 顶部信息卡 */
.info-card { display: flex; align-items: center; gap: 14px; margin: 16px 16px 0; background: #fff; border-radius: 12px; padding: 16px; }
.info-left { flex-shrink: 0; }
.avatar-placeholder { width: 60px; height: 60px; border-radius: 8px; background: linear-gradient(135deg, #667eea, #764ba2); color: #fff; font-size: 24px; font-weight: 700; display: flex; align-items: center; justify-content: center; }
.info-right { flex: 1; min-width: 0; }
.info-name { font-size: 18px; font-weight: 700; color: #323233; display: flex; align-items: center; }
.info-meta { font-size: 13px; color: #969799; margin-top: 4px; display: flex; gap: 8px; flex-wrap: wrap; }

/* 分隔线 */
.ref-divider { display: flex; align-items: center; margin: 16px 16px 0; color: #c0c4cc; font-size: 12px; }
.ref-divider::before, .ref-divider::after { content: ''; flex: 1; height: 1px; background: #ebedf0; }
.ref-divider span { padding: 0 12px; }

.section-title { padding: 16px 16px 8px; font-size: 15px; font-weight: 600; color: #323233; }
.section-sub { font-size: 12px; font-weight: 400; color: #969799; margin-left: 8px; }

.empty-val { color: #c0c4cc !important; }

/* 历史卡片 */
.history-card { background: #fff; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; }
.history-date { font-size: 13px; font-weight: 600; color: #323233; }
.history-summary { font-size: 12px; color: #969799; margin-top: 4px; display: flex; flex-direction: column; gap: 2px; }

/* 评估概览三列 */
.score-overview { display: flex; margin: 0 16px 8px; background: #fff; border-radius: 8px; padding: 14px 0; }
.score-col { flex: 1; text-align: center; border-right: 1px solid #f5f5f5; }
.score-col:last-child { border-right: none; }
.score-label { font-size: 12px; color: #969799; margin-bottom: 4px; }
.score-val { font-size: 20px; font-weight: 700; color: #323233; }

/* 趋势箭头 */
.trend { font-size: 14px; margin-left: 2px; }
.trend-good { color: #67c23a; }
.trend-bad { color: #f56c6c; }
.trend-neutral { color: #c0c4cc; }

/* 近期记录卡片 */
.record-card { padding: 12px 16px; border-bottom: 1px solid #f5f5f5; }
.record-card:last-child { border-bottom: none; }
.record-header { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; }
.record-date { font-size: 14px; font-weight: 600; color: #323233; }
.record-scores { display: flex; gap: 16px; font-size: 13px; color: #646566; }
.record-scores b { color: #323233; }
.record-assessor { font-size: 12px; color: #969799; margin-top: 4px; }

/* 维度条形图 */
.dim-chart { padding: 8px 16px 12px; }
.dim-group-label { font-size: 11px; color: #969799; font-weight: 600; margin: 8px 0 2px; }
.dim-group-desc { font-size: 10px; color: #c0c4cc; margin-bottom: 4px; line-height: 1.4; }
.dim-formula { font-size: 10px; color: #969799; margin-top: 8px; padding-top: 6px; border-top: 1px dashed #ebedf0; line-height: 1.4; }
.dim-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.dim-name { font-size: 13px; color: #646566; width: 72px; flex-shrink: 0; text-align: right; }
.dim-bar-bg { flex: 1; height: 14px; background: #f5f5f5; border-radius: 7px; overflow: hidden; }
.dim-bar { height: 100%; border-radius: 7px; transition: width 0.6s ease; min-width: 4px; }
.dim-score { font-size: 12px; color: #969799; width: 28px; text-align: right; flex-shrink: 0; }

/* 照片网格 */
.photo-grid { display: flex; flex-wrap: wrap; gap: 10px; padding: 0 16px 12px; }
.photo-grid-item { text-align: center; }
.photo-grid-date { font-size: 11px; color: #969799; margin-top: 4px; }
</style>
