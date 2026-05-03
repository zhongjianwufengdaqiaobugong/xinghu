<template>
  <div class="assessment-manage">
    <el-row :gutter="20">
      <!-- 左侧：维度列表 -->
      <el-col :span="8">
        <el-card shadow="hover" class="dim-card">
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-weight:600">评估维度</span>
              <el-button type="primary" size="small" @click="openDimDialog">
                <el-icon><Plus /></el-icon>新增维度
              </el-button>
            </div>
          </template>
          <div v-loading="loadingDims">
            <div class="dim-group-label">风险因素</div>
            <div v-for="d in riskDims" :key="d.id"
              class="dim-item" :class="{ active: selectedDim?.id === d.id }" @click="selectDim(d)">
              <div class="dim-item-main">
                <span class="dim-name">{{ d.name }}</span>
                <el-tag size="small" type="danger" round>{{ d.item_count }}题</el-tag>
              </div>
              <div class="dim-meta">权重 {{ d.weight }} · {{ d.is_predefined ? '系统预设' : '自定义' }}</div>
            </div>
            <div class="dim-group-label" style="margin-top:16px">韧性因素</div>
            <div v-for="d in protectiveDims" :key="d.id"
              class="dim-item" :class="{ active: selectedDim?.id === d.id }" @click="selectDim(d)">
              <div class="dim-item-main">
                <span class="dim-name">{{ d.name }}</span>
                <el-tag size="small" type="success" round>{{ d.item_count }}题</el-tag>
              </div>
              <div class="dim-meta">权重 {{ d.weight }} · {{ d.is_predefined ? '系统预设' : '自定义' }}</div>
            </div>
            <div v-if="!loadingDims && dimensions.length === 0" class="empty-tip">暂无评估维度</div>
          </div>
        </el-card>
      </el-col>

      <!-- 右侧：题目列表 -->
      <el-col :span="16">
        <el-card shadow="hover" class="item-card">
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center">
              <span style="font-weight:600">
                {{ selectedDim ? `${selectedDim.name} - 题目管理` : '请选择维度' }}
              </span>
              <el-button type="primary" size="small" @click="openItemDialog" :disabled="!selectedDim">
                <el-icon><Plus /></el-icon>新增题目
              </el-button>
            </div>
          </template>
          <div v-loading="loadingItems">
            <div v-if="!selectedDim" class="empty-tip">请在左侧选择一个评估维度</div>
            <div v-else-if="items.length === 0" class="empty-tip">该维度暂无题目</div>
            <div v-for="(item, idx) in items" :key="item.id" class="question-item">
              <div class="question-header">
                <span class="question-index">Q{{ idx + 1 }}</span>
                <span class="question-text">{{ item.question }}</span>
                <div class="question-actions">
                  <el-tag v-if="item.is_reverse" size="small" type="warning">反向</el-tag>
                  <el-tag size="small" :type="item.is_predefined ? 'info' : ''">
                    {{ item.is_predefined ? '预设' : '自定义' }}
                  </el-tag>
                  <el-button type="primary" link size="small" @click="openEditItem(item)">编辑</el-button>
                  <el-button type="danger" link size="small" @click="toggleItemStatus(item)" v-if="!item.is_predefined">
                    {{ item.status === 1 ? '禁用' : '启用' }}
                  </el-button>
                </div>
              </div>
              <div v-if="item.description" class="question-desc">{{ item.description }}</div>
              <div class="score-labels">
                <span>评分范围: {{ item.score_min }}-{{ item.score_max }}</span>
                <template v-if="item.score_labels">
                  <span class="label-sep">|</span>
                  <span v-for="(label, score) in item.score_labels" :key="score" class="score-label-item">
                    {{ score }}={{ label }}
                  </span>
                </template>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 新增维度弹窗 -->
    <el-dialog v-model="showDimDialog" title="新增评估维度" width="480px" :close-on-click-modal="false">
      <el-form :model="dimForm" label-width="80px">
        <el-form-item label="维度名称">
          <el-input v-model="dimForm.name" placeholder="输入维度名称" />
          <div class="suggestions" v-if="!dimForm.name">
            <span class="sug-label">示例：</span>
            <span class="sug-tag" @click="dimForm.name = '情绪调节'">情绪调节</span>
            <span class="sug-tag" @click="dimForm.name = '学业表现'">学业表现</span>
          </div>
        </el-form-item>
        <el-form-item label="维度代码">
          <el-input v-model="dimForm.code" placeholder="输入英文代码" />
          <div class="suggestions" v-if="!dimForm.code">
            <span class="sug-label">示例：</span>
            <span class="sug-tag" @click="dimForm.code = 'emotion_reg'">emotion_reg</span>
            <span class="sug-tag" @click="dimForm.code = 'academic'">academic</span>
          </div>
        </el-form-item>
        <el-form-item label="类别">
          <el-radio-group v-model="dimForm.category">
            <el-radio value="risk">风险因素</el-radio>
            <el-radio value="protective">韧性因素</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="权重">
          <el-input-number v-model="dimForm.weight" :min="0.1" :max="5" :step="0.1" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="dimForm.description" type="textarea" :rows="2" placeholder="维度描述（选填）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDimDialog = false">取消</el-button>
        <el-button type="primary" :loading="dimSaving" @click="submitDimension">确认创建</el-button>
      </template>
    </el-dialog>

    <!-- 新增/编辑题目弹窗 -->
    <el-dialog v-model="showItemDialog" :title="editingItem ? '编辑题目' : '新增题目'" width="540px" :close-on-click-modal="false">
      <el-form :model="itemForm" label-width="80px">
        <el-form-item label="题目内容">
          <el-input v-model="itemForm.question" type="textarea" :rows="2" placeholder="请输入评估问题" />
        </el-form-item>
        <el-form-item label="题目说明">
          <el-input v-model="itemForm.description" placeholder="选填" />
        </el-form-item>
        <el-form-item label="分值范围" v-if="!editingItem">
          <el-col :span="11">
            <el-input-number v-model="itemForm.score_min" :min="0" :max="10" placeholder="最低" style="width:100%" />
          </el-col>
          <el-col :span="2" style="text-align:center;line-height:32px">-</el-col>
          <el-col :span="11">
            <el-input-number v-model="itemForm.score_max" :min="1" :max="10" placeholder="最高" style="width:100%" />
          </el-col>
        </el-form-item>
        <el-form-item label="反向计分">
          <el-switch v-model="itemForm.is_reverse" :active-value="1" :inactive-value="0" />
          <span style="margin-left:8px;color:#909399;font-size:14px">反向题得分=最高分+最低分-实际得分</span>
        </el-form-item>
        <el-form-item label="评分标签">
          <div style="font-size:14px;color:#909399;margin-bottom:8px">每行一个，格式：分数=标签，如 1=从不</div>
          <el-input v-model="itemForm.score_labels_text" type="textarea" :rows="3"
            placeholder="1=从不&#10;2=偶尔&#10;3=有时&#10;4=经常&#10;5=总是" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showItemDialog = false">取消</el-button>
        <el-button type="primary" :loading="itemSaving" @click="submitItem">
          {{ editingItem ? '保存修改' : '确认创建' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, reactive } from 'vue'
import { useUserStore } from '../stores/user'
import { ElMessage } from 'element-plus'
import api from '../api'

const userStore = useUserStore()
const oc = userStore.orgCode

const dimensions = ref([])
const items = ref([])
const selectedDim = ref(null)
const loadingDims = ref(false)
const loadingItems = ref(false)

const riskDims = computed(() => dimensions.value.filter(d => d.category === 'risk'))
const protectiveDims = computed(() => dimensions.value.filter(d => d.category === 'protective'))

async function loadDimensions() {
  loadingDims.value = true
  try {
    dimensions.value = await api.get(`/assessment/${oc}/dimensions`)
  } finally { loadingDims.value = false }
}

async function selectDim(dim) {
  selectedDim.value = dim
  loadingItems.value = true
  try {
    items.value = await api.get(`/assessment/${oc}/dimensions/${dim.id}/items`)
  } finally { loadingItems.value = false }
}

// 维度弹窗
const showDimDialog = ref(false)
const dimSaving = ref(false)
const dimForm = reactive({ name: '', code: '', category: 'risk', weight: 1.0, description: '' })

function openDimDialog() {
  dimForm.name = ''; dimForm.code = ''; dimForm.category = 'risk'; dimForm.weight = 1.0; dimForm.description = ''
  showDimDialog.value = true
}

async function submitDimension() {
  if (!dimForm.name || !dimForm.code) return ElMessage.warning('请填写维度名称和代码')
  dimSaving.value = true
  try {
    await api.post(`/assessment/${oc}/dimensions`, dimForm)
    ElMessage.success('创建成功')
    showDimDialog.value = false
    loadDimensions()
  } finally { dimSaving.value = false }
}

// 题目弹窗
const showItemDialog = ref(false)
const itemSaving = ref(false)
const editingItem = ref(null)
const itemForm = reactive({
  question: '', description: '', score_min: 1, score_max: 5,
  is_reverse: 0, score_labels_text: ''
})

function openItemDialog() {
  editingItem.value = null
  itemForm.question = ''; itemForm.description = ''; itemForm.score_min = 1
  itemForm.score_max = 5; itemForm.is_reverse = 0; itemForm.score_labels_text = ''
  showItemDialog.value = true
}

function openEditItem(item) {
  editingItem.value = item
  itemForm.question = item.question
  itemForm.description = item.description || ''
  itemForm.is_reverse = item.is_reverse
  if (item.score_labels) {
    itemForm.score_labels_text = Object.entries(item.score_labels).map(([k, v]) => `${k}=${v}`).join('\n')
  } else {
    itemForm.score_labels_text = ''
  }
  showItemDialog.value = true
}

function parseScoreLabels(text) {
  if (!text.trim()) return null
  const labels = {}
  text.split('\n').forEach(line => {
    const m = line.trim().match(/^(\d+)\s*=\s*(.+)$/)
    if (m) labels[m[1]] = m[2]
  })
  return Object.keys(labels).length > 0 ? labels : null
}

async function submitItem() {
  if (!itemForm.question) return ElMessage.warning('请填写题目内容')
  const scoreLabels = parseScoreLabels(itemForm.score_labels_text)
  itemSaving.value = true
  try {
    if (editingItem.value) {
      await api.put(`/assessment/${oc}/items/${editingItem.value.id}`, {
        question: itemForm.question,
        description: itemForm.description || null,
        is_reverse: itemForm.is_reverse,
        score_labels: scoreLabels,
      })
      ElMessage.success('修改成功')
    } else {
      await api.post(`/assessment/${oc}/items`, {
        dimension_id: selectedDim.value.id,
        question: itemForm.question,
        description: itemForm.description || null,
        score_min: itemForm.score_min,
        score_max: itemForm.score_max,
        is_reverse: itemForm.is_reverse,
        score_labels: scoreLabels,
      })
      ElMessage.success('创建成功')
    }
    showItemDialog.value = false
    selectDim(selectedDim.value)
  } finally { itemSaving.value = false }
}

async function toggleItemStatus(item) {
  const newStatus = item.status === 1 ? 0 : 1
  await api.put(`/assessment/${oc}/items/${item.id}`, { status: newStatus })
  ElMessage.success(newStatus === 1 ? '已启用' : '已禁用')
  selectDim(selectedDim.value)
}

onMounted(loadDimensions)
</script>

<style scoped>
.assessment-manage { min-height: calc(100vh - 120px); }
.dim-card, .item-card { border-radius: 12px; }
.dim-group-label { font-size:14px; font-weight: 600; color: #909399; padding: 8px 0 4px; text-transform: uppercase; }
.dim-item { padding: 10px 12px; border-radius: 8px; cursor: pointer; transition: all 0.15s; margin-bottom: 4px; }
.dim-item:hover { background: #f5f7fa; }
.dim-item.active { background: #ecf5ff; border-left: 3px solid #409eff; }
.dim-item-main { display: flex; justify-content: space-between; align-items: center; }
.dim-name { font-weight: 500; color: #303133; font-size: 14px; }
.dim-meta { font-size:14px; color: #c0c4cc; margin-top: 2px; }
.empty-tip { text-align: center; color: #c0c4cc; padding: 40px 0; }

.question-item { padding: 14px 16px; border: 1px solid #f0f0f0; border-radius: 10px; margin-bottom: 10px; transition: box-shadow 0.2s; }
.question-item:hover { box-shadow: 0 2px 8px rgba(0,0,0,0.06); }
.question-header { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.question-index { font-weight: 700; color: #409eff; font-size:15px; flex-shrink: 0; }
.question-text { flex: 1; font-size: 14px; color: #303133; }
.question-actions { display: flex; gap: 6px; align-items: center; flex-shrink: 0; }
.question-desc { font-size:14px; color: #909399; margin-top: 6px; padding-left: 28px; }
.score-labels { font-size:14px; color: #c0c4cc; margin-top: 6px; padding-left: 28px; }
.label-sep { margin: 0 4px; }
.score-label-item { margin-right: 8px; }
.suggestions { margin-top: 6px; display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.sug-label { font-size:14px; color: #909399; }
.sug-tag { font-size:14px; color: #409eff; background: #ecf5ff; border: 1px solid #d9ecff; border-radius: 4px; padding: 2px 8px; cursor: pointer; transition: all 0.2s; }
.sug-tag:hover { background: #409eff; color: #fff; }
</style>
