<template>
  <el-card shadow="hover" class="page-card">
    <div class="page-toolbar">
      <div class="filter-group">
        <el-select v-model="filterArea" placeholder="筛选服务队" clearable style="width:160px" @change="onAreaChange">
          <el-option v-for="a in areas" :key="a.id" :label="a.name" :value="a.id" />
        </el-select>
        <el-select v-model="filterRoom" placeholder="筛选小组" clearable style="width:200px" @change="loadQRList">
          <el-option v-for="r in filteredRooms" :key="r.id" :label="r.name || r.number" :value="r.id" />
        </el-select>
      </div>
      <div class="btn-group">
        <el-button type="success" @click="exportExcel" :loading="exporting"><el-icon><Download /></el-icon>导出Excel</el-button>
        <el-button type="primary" @click="printQRCodes"><el-icon><Printer /></el-icon>打印二维码</el-button>
      </div>
    </div>

    <div style="margin-bottom:10px;color:#909399;font-size:15px">共 <b style="color:#303133;font-size:15px">{{ qrList.length }}</b> 项学生</div>
    <!-- Print Preview -->
    <div ref="printArea" class="qr-print-area">
      <div class="qr-grid">
        <div v-for="(item, idx) in qrList" :key="item.asset_code" class="qr-item">
          <div class="qr-seq">{{ idx + 1 }}</div>
          <img :src="item.qr_code_path" class="qr-img" />
          <div class="qr-info">
            <div class="qr-code">{{ item.asset_code }}</div>
            <div class="qr-name">{{ item.category === item.name ? item.name : item.category + ' · ' + item.name }}{{ item.seq_label ? ' ' + item.seq_label : '' }}</div>
            <div class="qr-detail">{{ item.area_name }} {{ item.room_name || item.room_number }}</div>
          </div>
        </div>
      </div>
      <div v-if="qrList.length === 0" class="empty-tip">暂无已审核的学生二维码</div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useUserStore } from '../stores/user'
import api from '../api'
import { ElMessage } from 'element-plus'

const userStore = useUserStore()
const oc = userStore.orgCode
const areas = ref([])
const rooms = ref([])
const qrList = ref([])
const filterArea = ref(null)
const filterRoom = ref(null)
const printArea = ref(null)
const exporting = ref(false)

const filteredRooms = computed(() => {
  if (!filterArea.value) return rooms.value
  return rooms.value.filter(r => r.area_id === filterArea.value)
})

async function loadAreas() { areas.value = await api.get(`/admin/${oc}/areas`) }
async function loadRooms() { rooms.value = await api.get(`/admin/${oc}/rooms`) }
async function loadQRList() {
  const params = {}
  if (filterRoom.value) params.room_id = filterRoom.value
  else if (filterArea.value) params.area_id = filterArea.value
  qrList.value = await api.get(`/admin/${oc}/assets/qrcode-list`, { params })
}

function onAreaChange() {
  filterRoom.value = null
  loadQRList()
}

function exportExcel() {
  const params = new URLSearchParams()
  if (filterRoom.value) params.set('room_id', filterRoom.value)
  else if (filterArea.value) params.set('area_id', filterArea.value)
  const qs = params.toString() ? `?${params.toString()}` : ''
  const url = `/api/admin/${oc}/export/room-assets${qs}`
  const token = localStorage.getItem('token')
  exporting.value = true
  fetch(url, { headers: { 'Authorization': `Bearer ${token}` } })
    .then(res => {
      if (!res.ok) throw new Error('导出失败')
      return res.blob()
    })
    .then(blob => {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = '学生清单_二维码.xlsx'
      a.click()
      URL.revokeObjectURL(a.href)
      ElMessage.success('导出成功')
    })
    .catch(() => ElMessage.error('导出失败，请稍后重试'))
    .finally(() => { exporting.value = false })
}

function printQRCodes() {
  const printContent = printArea.value.innerHTML
  const win = window.open('', '_blank')
  if (!win) {
    ElMessage.warning('浏览器阻止了弹窗，请允许弹窗后重试')
    return
  }
  win.document.write(`<!DOCTYPE html><html><head><title>学生二维码</title><style>
    body { font-family: -apple-system, sans-serif; padding: 20px; }
    .qr-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
    .qr-item { display: flex; align-items: center; gap: 10px; border: 1px solid #ddd; border-radius: 8px; padding: 12px; page-break-inside: avoid; position: relative; }
    .qr-seq { position: absolute; top: 4px; left: 8px; font-size: 10px; color: #999; font-weight: 600; }
    .qr-img { width: 80px; height: 80px; }
    .qr-code { font-weight: 700; font-size: 14px; }
    .qr-name { font-size:15px; font-weight: 600; color: #333; margin-top: 2px; }
    .qr-detail { font-size:14px; color: #666; margin-top: 2px; }
    @media print { .qr-grid { grid-template-columns: repeat(3, 1fr); } }
  </style></head><body>${printContent}</body></html>`)
  win.document.close()
  win.print()
}

onMounted(async () => {
  loadAreas(); loadRooms()
  // 先补生成缺失的二维码，再加载列表
  try { await api.post(`/admin/${oc}/assets/regenerate-qrcodes`) } catch {}
  loadQRList()
})
</script>

<style scoped>
.page-card { border-radius: 12px; }
.page-toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; flex-wrap: wrap; gap: 10px; }
.filter-group { display: flex; gap: 10px; }
.btn-group { display: flex; gap: 10px; }
.qr-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.qr-item { display: flex; align-items: center; gap: 12px; border: 1px solid #e4e7ed; border-radius: 8px; padding: 14px; position: relative; }
.qr-seq { position: absolute; top: 6px; left: 10px; font-size: 11px; color: #909399; font-weight: 600; }
.qr-img { width: 80px; height: 80px; }
.qr-code { font-weight: 700; font-size: 14px; color: #303133; }
.qr-name { font-size:15px; font-weight: 600; color: #606266; margin-top: 2px; }
.qr-detail { font-size:14px; color: #909399; margin-top: 2px; }
.empty-tip { text-align: center; color: #c0c4cc; padding: 60px 0; }
</style>
