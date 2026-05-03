<template>
  <div class="login-page">
    <div class="login-header">
      <div class="app-icon">📋</div>
      <h1>星护</h1>
      <p>输入编号或小组名 + 公共密码进入任务</p>
    </div>
    <div class="login-form">
      <van-cell-group inset>
        <van-field
          v-model="roomInput"
          label="小组"
          placeholder="输入编号或小组名"
          clearable
          @update:model-value="onRoomInput"
          @focus="onRoomFocus"
          @clear="clearRoom"
        />
      </van-cell-group>

      <!-- Room suggestions -->
      <div v-if="showSuggestions && suggestions.length > 0" class="suggestions">
        <div
          v-for="item in suggestions"
          :key="item.id"
          class="suggestion-item"
          :class="{ active: selectedRoom?.id === item.id }"
          @click="selectRoom(item)"
        >
          <span class="room-name">{{ item.name || item.number }}</span>
          <span class="area-name">{{ item.area_name }}</span>
        </div>
      </div>
      <div v-if="showSuggestions && suggestions.length === 0 && roomInput.length > 0" class="suggestions">
        <div class="suggestion-empty">未找到匹配的小组</div>
      </div>

      <van-cell-group inset style="margin-top:12px">
        <van-field v-model="form.password" type="password" label="密码" placeholder="请输入公共密码" clearable />
      </van-cell-group>
      <div style="padding:24px 16px">
        <van-button type="primary" block round size="large" :loading="loading" @click="handleLogin">进入任务</van-button>
      </div>
      <p class="disclaimer">本系统为个人技术作品展示，不提供商业服务，数据不保证持久保存</p>
      <p class="disclaimer"><a href="https://beian.miit.gov.cn/" target="_blank" style="color:#999">鲁ICP备2026014219号</a></p>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast as _showToast } from 'vant'
import api from '../api'

function showToast(msg) { _showToast({ message: msg, position: 'top', duration: 3000, className: 'error-toast' }) }

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const orgCode = route.params.orgCode

const roomInput = ref('')
const selectedRoom = ref(null)
const suggestions = ref([])
const showSuggestions = ref(false)
const form = reactive({ password: '' })
let searchTimer = null
let selectingRoom = false

function onRoomInput(val) {
  if (selectingRoom) return
  selectedRoom.value = null
  clearTimeout(searchTimer)
  if (!val.trim()) {
    suggestions.value = []
    showSuggestions.value = false
    return
  }
  searchTimer = setTimeout(() => searchRooms(val.trim()), 200)
}

function onRoomFocus() {
  if (roomInput.value.trim()) {
    searchRooms(roomInput.value.trim())
  } else {
    // Show all rooms when empty focus
    searchRooms('')
  }
}

async function searchRooms(q) {
  try {
    suggestions.value = await api.get(`/mobile/${orgCode}/rooms/search`, { params: { q } })
    showSuggestions.value = true
  } catch (e) { /* ignore */ }
}

function selectRoom(item) {
  selectingRoom = true
  selectedRoom.value = item
  roomInput.value = item.name || item.number
  showSuggestions.value = false
  nextTick(() => { selectingRoom = false })
}

function clearRoom() {
  selectedRoom.value = null
  roomInput.value = ''
  suggestions.value = []
  showSuggestions.value = false
}

async function handleLogin() {
  if (!roomInput.value.trim() || !form.password) {
    return showToast('请填写小组和密码')
  }
  loading.value = true
  try {
    const payload = { org_code: orgCode, password: form.password }
    if (selectedRoom.value) {
      payload.room_id = selectedRoom.value.id
    } else {
      const input = roomInput.value.trim()
      const isNumeric = /^\d+$/.test(input)
      payload.room_number = isNumeric ? input : ''
      payload.room_name = isNumeric ? '' : input
    }
    const res = await api.post(`/mobile/${orgCode}/login`, payload)
    sessionStorage.setItem('m_token', res.access_token)
    sessionStorage.setItem('m_info', JSON.stringify(res))
    if (res.task_type === 'register') {
      router.replace(`/register/${orgCode}`)
    } else {
      router.replace(`/inventory/${orgCode}`)
    }
  } catch (e) { /* handled by interceptor */ }
  loading.value = false
}
</script>

<style scoped>
.login-page { min-height: 100vh; background: linear-gradient(180deg, #667eea 0%, #764ba2 40%, #f7f8fa 40%); }
.login-header { text-align: center; padding: 50px 20px 30px; color: #fff; }
.app-icon { font-size: 48px; margin-bottom: 12px; }
.login-header h1 { font-size: 26px; margin-bottom: 8px; }
.login-header p { opacity: 0.8; font-size: 14px; }
.login-form { margin-top: 10px; }
.suggestions { margin: 4px 16px 0; background: #fff; border-radius: 8px; box-shadow: 0 2px 12px rgba(0,0,0,0.1); max-height: 240px; overflow-y: auto; }
.suggestion-item { padding: 12px 16px; display: flex; align-items: center; gap: 8px; border-bottom: 1px solid #f5f5f5; cursor: pointer; }
.suggestion-item:last-child { border-bottom: none; }
.suggestion-item:active, .suggestion-item.active { background: #ecf5ff; }
.room-num { font-weight: 600; color: #303133; min-width: 40px; }
.room-name { color: #606266; flex: 1; }
.area-name { color: #909399; font-size: 12px; }
.suggestion-empty { padding: 16px; text-align: center; color: #c0c4cc; font-size: 14px; }
.disclaimer { text-align: center; margin: 0 16px; font-size: 12px; color: #999; }
</style>
