// 从班组页面进「系统管理」的人，在那边显示「← 返回某某班组」（用户 2026-12-30）。
// 每个标签页各记各的（sessionStorage），刷新还在；从别处（总览、各厂页面）进系统管理就没有。
import { ref } from 'vue'
import { START_LOCATION } from 'vue-router'
import { getDept } from './dept'
import { useAuth } from './stores/auth'

const KEY = 'unit.back'
const read = () => { try { return JSON.parse(sessionStorage.getItem(KEY)) } catch { return null } }
export const unitBack = ref(read()) // { user, dept, path }

function save(v) {
  unitBack.value = v
  try { v ? sessionStorage.setItem(KEY, JSON.stringify(v)) : sessionStorage.removeItem(KEY) } catch { /* 存不了就刷新后没有 */ }
}

export function trackUnit(router) {
  router.afterEach((to, from, failure) => {
    if (failure || from === START_LOCATION || !to.meta.system || from.meta.system) return
    save(from.meta.unit ? { user: useAuth().user?.id, dept: getDept(), path: from.fullPath } : null)
  })
}
