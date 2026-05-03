<template>
  <div class="entry-page">
    <van-nav-bar title="独立评估" left-arrow @click-left="$router.back()" />

    <van-cell-group inset style="margin:16px">
      <van-field v-model="assessorName" label="评估人" placeholder="请输入您的姓名" clearable />
      <van-field v-model="searchKey" label="搜索学生" placeholder="输入学生姓名或编号" clearable @update:model-value="onSearch" />
    </van-cell-group>

    <div v-if="searching" style="text-align:center;padding:20px">
      <van-loading size="20px">搜索中...</van-loading>
    </div>

    <van-cell-group inset style="margin:12px 16px" v-if="students.length > 0">
      <van-cell v-for="s in students" :key="s.id"
        :title="s.name" :label="`${s.asset_code || ''} · ${s.room_name || s.room_number || ''} · ${s.area_name || ''}`"
        is-link @click="startAssessment(s)">
        <template #right-icon>
          <van-tag v-if="s.risk_level && s.risk_level !== 'unknown'"
            :type="{ low: 'success', medium: 'warning', high: 'danger', critical: 'danger' }[s.risk_level]"
            size="medium">
            {{ { low: '低', medium: '中', high: '高', critical: '极高' }[s.risk_level] }}
          </van-tag>
          <span v-else style="color:#c8c9cc;font-size:12px">未评估</span>
        </template>
      </van-cell>
    </van-cell-group>

    <van-empty v-if="!searching && searched && students.length === 0" description="未找到匹配学生" />
    <div v-if="!searched && !searching" style="text-align:center;padding:40px 0;color:#c8c9cc;font-size:14px">
      输入学生姓名开始搜索
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast as _showToast } from 'vant'
import api from '../api'

function showToast(msg) { _showToast({ message: msg, position: 'top', duration: 3000, className: 'error-toast' }) }

const route = useRoute()
const router = useRouter()
const orgCode = route.params.orgCode

const assessorName = ref(sessionStorage.getItem('m_employee_name') || '')
const searchKey = ref('')
const students = ref([])
const searching = ref(false)
const searched = ref(false)
let searchTimer = null

async function onSearch(val) {
  clearTimeout(searchTimer)
  const keyword = (val || '').trim()
  if (!keyword) {
    students.value = []
    searched.value = false
    return
  }
  searchTimer = setTimeout(async () => {
    searching.value = true
    try {
      const res = await api.get(`/mobile/${orgCode}/assets/search`, { params: { q: keyword } })
      students.value = res || []
    } catch (e) {
      students.value = []
    }
    searched.value = true
    searching.value = false
  }, 400)
}

function startAssessment(student) {
  if (!assessorName.value.trim()) return showToast('请先输入评估人姓名')
  sessionStorage.setItem('m_employee_name', assessorName.value.trim())
  router.push({
    path: `/assessment/${orgCode}/${student.id}`,
    query: { assessor: assessorName.value.trim(), name: student.name }
  })
}
</script>

<style scoped>
.entry-page { min-height: 100vh; background: #f7f8fa; }
</style>
