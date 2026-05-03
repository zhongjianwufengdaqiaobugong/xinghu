import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useUserStore = defineStore('user', () => {
  const token = ref(localStorage.getItem('token') || '')
  let parsed = {}
  try { parsed = JSON.parse(localStorage.getItem('userInfo') || '{}') } catch { /* corrupted */ }
  const userInfo = ref(parsed)

  const isLoggedIn = computed(() => !!token.value)
  const orgCode = computed(() => userInfo.value.org_code || '')
  const orgName = computed(() => userInfo.value.org_name || '')
  const role = computed(() => userInfo.value.role || '')

  function setLogin(tokenVal, info) {
    token.value = tokenVal
    userInfo.value = info
    localStorage.setItem('token', tokenVal)
    localStorage.setItem('userInfo', JSON.stringify(info))
  }

  function logout() {
    token.value = ''
    userInfo.value = {}
    localStorage.removeItem('token')
    localStorage.removeItem('userInfo')
  }

  return { token, userInfo, isLoggedIn, orgCode, orgName, role, setLogin, logout }
})
