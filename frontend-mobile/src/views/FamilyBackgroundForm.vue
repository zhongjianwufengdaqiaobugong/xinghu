<template>
  <div class="bg-page">
    <van-nav-bar :title="isEdit ? '编辑家访记录' : '新增家访记录'" left-arrow @click-left="goBack" />
    <van-loading v-if="loading" size="36px" style="text-align:center;margin-top:60px" />
    <template v-else>
      <van-form @submit="onSave">
        <van-cell-group inset title="基本信息" style="margin-top:16px">
          <van-field v-model="form.recorder_name" label="记录人" placeholder="填写记录人姓名"
            required :rules="[{ required: true, message: '请填写记录人' }]" :disabled="isEdit" />
          <van-field v-model="visitDateDisplay" label="家访日期" readonly is-link placeholder="选择日期"
            @click="showDatePicker = true" />
        </van-cell-group>

        <!-- 分类观察指引 -->
        <van-cell-group inset title="观察指引（按类别描述你看到的）" style="margin-top:12px">
          <div class="observe-guide">
            <div class="guide-category">
              <div class="guide-label">🏠 家庭与生活</div>
              <div class="guide-hint">看：家里几口人？谁在照顾孩子？有没有兄弟姐妹？房子大小、新旧、干净程度？有没有独立书桌？</div>
            </div>
            <div class="guide-category">
              <div class="guide-label">💰 经济与就业</div>
              <div class="guide-hint">问：父母做什么工作？在家还是外出？家里收入大概多少？是否低保户？有什么特别的经济困难？</div>
            </div>
            <div class="guide-category">
              <div class="guide-label">🏥 健康与安全</div>
              <div class="guide-hint">看/问：家人有没有生病、残障的？最近有没有意外变故（离婚、去世、失业等）？孩子身体状况如何？</div>
            </div>
            <div class="guide-category">
              <div class="guide-label">📚 教育与支持</div>
              <div class="guide-hint">看：墙上有没有奖状？有没有课外书？问：家长什么文化水平？有没有亲戚邻居帮忙辅导或照看？</div>
            </div>
          </div>

          <van-field v-model="rawObservation" label="" type="textarea" rows="5" autosize
            placeholder="用自己的话描述你看到和听到的情况，不用分类，想到什么说什么。AI会自动帮你整理到下方各分类。" />
          <div style="padding:8px 16px;text-align:right">
            <van-button size="small" type="primary" plain :loading="aiProcessing"
              loading-text="AI整理中..." @click="onAiProcess" :disabled="!rawObservation.trim()">
              AI整理到下方各字段
            </van-button>
          </div>
        </van-cell-group>

        <van-cell-group inset title="家庭情况" style="margin-top:12px">
          <van-field v-model="form.cat_family_living" label="家庭与生活" type="textarea" rows="3"
            placeholder="家里几口人、谁照顾孩子、兄弟姐妹、住什么房子等" autosize />
          <van-field v-model="form.cat_economy" label="经济与就业" type="textarea" rows="3"
            placeholder="父母做什么工作、收入情况、有什么困难等" autosize />
          <van-field v-model="form.cat_health_safety" label="健康与安全" type="textarea" rows="3"
            placeholder="家人有无重大疾病/残障、有无突发变故等" autosize />
          <van-field v-model="form.cat_education_support" label="教育与支持" type="textarea" rows="3"
            placeholder="家长文化水平、孩子学习环境、有无亲戚邻里帮助等" autosize />
        </van-cell-group>

        <div style="padding:24px 16px 40px">
          <van-button type="primary" block round native-type="submit" :loading="saving">保存</van-button>
        </div>
      </van-form>

      <!-- 家访日期选择器 -->
      <van-popup v-model:show="showDatePicker" position="bottom" round>
        <van-date-picker v-model="datePickerVal" title="家访日期"
          :min-date="new Date(2020, 0, 1)" :max-date="new Date()"
          @confirm="onDateConfirm" @cancel="showDatePicker = false" />
      </van-popup>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast } from 'vant'
import api from '../api'

const route = useRoute()
const router = useRouter()
const orgCode = route.params.orgCode
const assetId = route.params.assetId
const bgId = route.params.bgId
const isEdit = !!bgId

const loading = ref(isEdit)
const saving = ref(false)
const aiProcessing = ref(false)
const rawObservation = ref('')

const form = reactive({
  recorder_name: '',
  visit_date: '',
  cat_family_living: '', cat_economy: '',
  cat_health_safety: '', cat_education_support: '',
})

const showDatePicker = ref(false)
const now = new Date()
const datePickerVal = ref([String(now.getFullYear()), String(now.getMonth() + 1).padStart(2, '0'), String(now.getDate()).padStart(2, '0')])
const visitDateDisplay = computed(() => form.visit_date || '')

function onDateConfirm({ selectedValues }) {
  form.visit_date = selectedValues.join('-')
  showDatePicker.value = false
}

function goBack() {
  router.back()
}

async function onAiProcess() {
  const text = rawObservation.value.trim()
  if (!text) return
  aiProcessing.value = true
  try {
    const data = await api.post(`/profile/${orgCode}/mobile/students/${assetId}/process-observation`, { raw_text: text })
    const fields = data.fields || {}
    // 只填充AI返回的字段，不清空用户已填写的其他字段
    const validKeys = Object.keys(form)
    for (const [key, value] of Object.entries(fields)) {
      if (validKeys.includes(key) && value) {
        form[key] = value
      }
    }
    showToast({ message: 'AI整理完成，请检查确认', position: 'top' })
  } catch (e) {
    showToast({ message: 'AI整理失败，请手动填写', position: 'top' })
  } finally {
    aiProcessing.value = false
  }
}

async function loadBg() {
  // 从query参数自动填入（任务流程传过来的）
  if (route.query.recorder && !isEdit) {
    form.recorder_name = route.query.recorder
  }
  if (!form.visit_date && !isEdit) {
    const d = new Date()
    form.visit_date = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`
    datePickerVal.value = form.visit_date.split('-')
  }
  if (!isEdit) return
  try {
    const data = await api.get(`/profile/${orgCode}/mobile/students/${assetId}/family-backgrounds`)
    const bg = (data.records || []).find(r => r.id === Number(bgId))
    if (bg) {
      const fields = Object.keys(form)
      fields.forEach(f => { form[f] = bg[f] || '' })
      if (bg.raw_observation) rawObservation.value = bg.raw_observation
      if (form.visit_date) {
        datePickerVal.value = form.visit_date.split('-')
      }
    }
  } catch (e) { /* ignore */ }
  loading.value = false
}

async function onSave() {
  saving.value = true
  try {
    const payload = { ...form }
    // 附带原始观察描述
    if (rawObservation.value.trim()) {
      payload.raw_observation = rawObservation.value.trim()
    }
    Object.keys(payload).forEach(k => { if (payload[k] === '') payload[k] = null })
    if (isEdit) {
      const { recorder_name, ...updateData } = payload
      await api.put(`/profile/${orgCode}/mobile/students/${assetId}/family-backgrounds/${bgId}`, updateData)
    } else {
      if (!payload.recorder_name) {
        showToast({ message: '请填写记录人', position: 'top' })
        saving.value = false
        return
      }
      await api.post(`/profile/${orgCode}/mobile/students/${assetId}/family-backgrounds`, payload)
    }
    showToast({ message: '保存成功', position: 'top' })
    setTimeout(() => router.back(), 600)
  } catch (e) {
    showToast({ message: '保存失败', position: 'top' })
  } finally {
    saving.value = false
  }
}

onMounted(loadBg)
</script>

<style scoped>
.bg-page { min-height: 100vh; background: #f7f8fa; }
.observe-guide { padding: 10px 16px 4px; }
.guide-category { margin-bottom: 10px; }
.guide-label { font-size: 13px; font-weight: 600; color: #323233; margin-bottom: 2px; }
.guide-hint { font-size: 12px; color: #969799; line-height: 1.5; }
</style>
