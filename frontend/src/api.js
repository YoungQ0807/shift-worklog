import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from './router'
import { i18n } from './i18n'
import { net, noteResponse } from './net'
import { translateError, translateValidation } from './apiErrors'
import { getDept } from './dept'

const api = axios.create({ baseURL: '/api', timeout: 20000 })
// 保存时服务器要当场翻译空着的语言：翻译开了思考时最多等 130 秒（translation_service.fill_names）
export const SLOW = { timeout: 150000 }

// 正在保存的请求，按发出的先后编号：键盘保存用（keyboard.js），这个弹窗上一次没存完不再点第二次
let lastWrite = 0
const writing = new Set()
export const writes = { last: () => lastWrite, busy: (from, to) => [...writing].some((n) => n > from && n <= to) }
const isWrite = (cfg) => cfg && !['get', 'head'].includes(cfg.method)

api.interceptors.request.use((cfg) => {
  if (isWrite(cfg)) writing.add(cfg.writeNo = ++lastWrite)
  const token = localStorage.getItem('token')
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  const dept = getDept()
  if (dept && !cfg.headers['X-Department']) cfg.headers['X-Department'] = String(dept)
  return cfg
})

api.interceptors.response.use(
  (r) => {
    writing.delete(r.config.writeNo)
    noteResponse(r)
    return r
  },
  (err) => {
    writing.delete(err.config?.writeNo)
    if (!err.response) {
      // 没有响应 = 网络不通；离线时不弹错误，由页面顶部的离线提示说明
      net.online = false
      if (!err.config?.silent && navigator.onLine) ElMessage.error(i18n.global.t('common.requestFailed'))
      return Promise.reject(err)
    }
    const status = err.response?.status
    if (status === 401 || status === 403) {
      // 上一个账号的迟到响应不能改变当前账号的登录状态。
      const requestAuth = err.config?.headers?.Authorization
      if (requestAuth && requestAuth !== `Bearer ${localStorage.getItem('token')}`) return Promise.reject(err)
    }
    if (status === 401 && router.currentRoute.value.name !== 'login') {
      localStorage.removeItem('token')
      router.push({ name: 'login' })
    } else if (status === 403 && err.response?.data?.detail === 'password change required') {
      if (router.currentRoute.value.name !== 'change-password') router.push({ name: 'change-password' })
    } else if (!err.config?.silent) {
      const detail = err.response?.data?.detail
      const loc = i18n.global.locale.value
      ElMessage.error(typeof detail === 'string' ? translateError(detail, loc, i18n.global.t)
        : Array.isArray(detail) && detail.length ? translateValidation(detail, loc) : i18n.global.t('common.requestFailed'))
    }
    return Promise.reject(err)
  },
)

export default api

/** 带登录令牌下载文件（Excel、CSV 等） */
export async function download(url, params, fallbackName) {
  const res = await api.get(url, { params, responseType: 'blob', timeout: 120000 })
  const cd = res.headers['content-disposition'] || ''
  const m = /filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/.exec(cd)
  const name = m ? decodeURIComponent(m[1] || m[2]) : fallbackName
  const a = document.createElement('a')
  a.href = URL.createObjectURL(res.data)
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
