// 当前车间（只有一个车间时用不到）：所有请求带 X-Department 头。
// 每个标签页各记各的（sessionStorage）：以前只存 localStorage，另一个标签页换了车间，这一页标题没变、数据却存进那个车间。
// localStorage 只用来让新开的标签页接着上次的车间。
// 服务器只对能切换车间的人（系统管理员、看任务范围为「全厂」的角色）认这个头，其他人永远是自己的车间。
const stores = () => [sessionStorage, localStorage]

function read(i) {
  try {
    const v = Number(stores()[i].getItem('dept'))
    return Number.isFinite(v) && v > 0 ? v : null
  } catch {
    return null
  }
}

let dept = read(0) ?? read(1)
if (dept) setDeptId(dept, 1) // 刷新这一页时还是这个车间

export const getDept = () => dept

export function setDeptId(id, count = 2) {
  dept = id || null
  for (let i = 0; i < count; i++) {
    try {
      const s = stores()[i]
      if (id) s.setItem('dept', String(id))
      else s.removeItem('dept')
    } catch { /* 存不了就只在这一次有效 */ }
  }
}
