// 厂（车间的上一级，只用于导航分组）和「进入某个车间」。
export const PLANTS = ['mining', 'concentrator', 'market']

// 先到首页再换车间：当前页面有没保存的改动时会先问，取消就不换
export async function enterDept(auth, router, id) {
  const off = router.afterEach((to, from, failure) => {
    off()
    if (to.name === 'home' && (!failure || from.name === 'home')) auth.setDept(id)
  })
  try { await router.push({ name: 'home' }) } finally { off() } // 首页没加载出来（断网）时也要取消，免得下次点别的才换
}
