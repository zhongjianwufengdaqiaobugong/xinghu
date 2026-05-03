<template>
  <div class="profile-page">
    <van-nav-bar title="编辑基本信息" left-arrow @click-left="goBack" />
    <van-loading v-if="loading" size="36px" style="text-align:center;margin-top:60px" />
    <template v-else>
      <van-form @submit="onSave">
        <van-cell-group inset title="基本信息" style="margin-top:16px">
          <van-field v-model="form.gender" label="性别" placeholder="如：男" />
          <van-field v-model="birthDateDisplay" label="出生日期" readonly is-link placeholder="选择日期"
            @click="showBirthPicker = true" />
          <van-field v-model="form.height" label="身高" placeholder="如：145cm" />
          <van-field v-model="form.personality" label="性格特征" placeholder="如：活泼开朗、阳光" />
          <van-field v-model="form.hobbies" label="兴趣爱好" type="textarea" rows="2"
            placeholder="如：喜欢画画、打篮球" autosize />
          <van-field v-model="form.dream" label="理想/愿望" placeholder="如：想当老师" />
          <van-field v-model="form.health_condition" label="健康状况" placeholder="如：近视、健康" />
        </van-cell-group>

        <van-cell-group inset title="学业信息" style="margin-top:12px">
          <van-field v-model="form.grade" label="年级" placeholder="如：小学五年级" />
          <van-field v-model="form.school_name" label="学校名称" placeholder="如：XX小学" />
          <van-field v-model="form.is_enrolled" label="是否在读" placeholder="如：在读" />
          <van-field v-model="form.favorite_subjects" label="喜欢/擅长学科" placeholder="如：语文、历史" />
          <van-field v-model="form.weak_subjects" label="薄弱学科" placeholder="如：数学" />
          <van-field v-model="form.academic_performance" label="学习成绩" placeholder="如：中等偏上" />
        </van-cell-group>

        <van-cell-group inset title="家庭与联系" style="margin-top:12px">
          <van-field v-model="form.family_members" label="家庭成员" type="textarea" rows="2"
            placeholder="如：父母+姐弟三人" autosize />
          <van-field v-model="form.contact_info" label="联系方式" type="textarea" rows="2"
            placeholder="电话/微信" autosize />
          <van-field v-model="form.residence" label="户籍/居住地" placeholder="如：广东省广州市" />
        </van-cell-group>

        <van-cell-group inset title="资助信息" style="margin-top:12px">
          <van-field v-model="firstAidDateDisplay" label="首次资助" readonly is-link placeholder="选择日期"
            @click="showAidPicker = true" />
          <van-field v-model="form.aid_years" label="资助年限" placeholder="如：3年" />
          <van-field v-model="form.aid_status" label="资助状态" placeholder="如：资助中" />
        </van-cell-group>

        <van-cell-group inset title="特殊需求" style="margin-top:12px">
          <van-field v-model="form.special_needs" label="特殊需求/备注" type="textarea" rows="2"
            placeholder="如：需要眼镜、缺文具等" autosize />
        </van-cell-group>

        <div style="padding:24px 16px 40px">
          <van-button type="primary" block round native-type="submit" :loading="saving">保存</van-button>
        </div>
      </van-form>

      <!-- 出生日期选择器 -->
      <van-popup v-model:show="showBirthPicker" position="bottom" round>
        <van-date-picker v-model="birthPickerVal" title="出生日期"
          :min-date="new Date(2000, 0, 1)" :max-date="new Date()"
          @confirm="onBirthConfirm" @cancel="showBirthPicker = false" />
      </van-popup>

      <!-- 首次资助日期选择器 -->
      <van-popup v-model:show="showAidPicker" position="bottom" round>
        <van-date-picker v-model="aidPickerVal" title="首次资助时间"
          :min-date="new Date(2000, 0, 1)" :max-date="new Date()"
          @confirm="onAidConfirm" @cancel="showAidPicker = false" />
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
const loading = ref(true)
const saving = ref(false)

const form = reactive({
  gender: '', birth_date: '', height: '', hobbies: '', personality: '',
  dream: '', health_condition: '',
  grade: '', school_name: '', is_enrolled: '',
  favorite_subjects: '', weak_subjects: '', academic_performance: '',
  residence: '', contact_info: '', family_members: '',
  first_aid_date: '', aid_years: '', aid_status: '',
  special_needs: '',
})

// 日期选择器
const showBirthPicker = ref(false)
const showAidPicker = ref(false)
const birthPickerVal = ref(['2010', '01', '01'])
const aidPickerVal = ref(['2024', '01', '01'])

const birthDateDisplay = computed(() => form.birth_date || '')
const firstAidDateDisplay = computed(() => form.first_aid_date || '')

function onBirthConfirm({ selectedValues }) {
  form.birth_date = selectedValues.join('-')
  showBirthPicker.value = false
}
function onAidConfirm({ selectedValues }) {
  form.first_aid_date = selectedValues.join('-')
  showAidPicker.value = false
}

function goBack() {
  router.back()
}

async function loadProfile() {
  try {
    const data = await api.get(`/profile/${orgCode}/mobile/students/${assetId}/profile`)
    const fields = Object.keys(form)
    fields.forEach(f => { form[f] = data[f] || '' })
    // 初始化日期选择器值
    if (form.birth_date) {
      birthPickerVal.value = form.birth_date.split('-')
    }
    if (form.first_aid_date) {
      aidPickerVal.value = form.first_aid_date.split('-')
    }
  } catch (e) { /* 尚未创建 */ }
  loading.value = false
}

async function onSave() {
  saving.value = true
  try {
    const payload = { ...form }
    Object.keys(payload).forEach(k => { if (payload[k] === '') payload[k] = null })
    await api.put(`/profile/${orgCode}/mobile/students/${assetId}/profile`, payload)
    showToast({ message: '保存成功', position: 'top' })
    setTimeout(() => router.back(), 600)
  } catch (e) {
    showToast({ message: '保存失败', position: 'top' })
  } finally {
    saving.value = false
  }
}

onMounted(loadProfile)
</script>

<style scoped>
.profile-page { min-height: 100vh; background: #f7f8fa; }
</style>
