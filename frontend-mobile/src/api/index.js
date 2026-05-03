import axios from 'axios'
import { showToast } from 'vant'

const api = axios.create({ baseURL: '/api', timeout: 30000 })

api.interceptors.request.use(config => {
  const token = sessionStorage.getItem('m_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  res => res.data,
  err => {
    if (err.response?.status === 401) {
      const info = JSON.parse(sessionStorage.getItem('m_info') || '{}')
      sessionStorage.removeItem('m_token')
      if (info.org_code && info.task_id) {
        window.location.hash = `#/login/${info.org_code}/${info.task_id}`
      }
      return Promise.reject(err)
    }
    if (!err.config?._silent) {
      const msg = err.response?.data?.detail || '请求失败'
      showToast({
        message: msg,
        position: 'top',
        duration: 3000,
        className: 'error-toast'
      })
    }
    return Promise.reject(err)
  }
)

export default api
