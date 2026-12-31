// CAD 图上的文字服务器读不了，由浏览器读出来交上去存着，以后就能搜（译文由服务器自己拼）。
// 打开图纸时顺便交；传上来还没人打开过的，有人用电脑打开资料窗口时在后台补读。
import api from './api'

const MAX_BACKGROUND = 10 * 1048576 // 再大的读起来页面会卡，等有人打开时再读
const tried = new Set() // 读不了的这次不再试

export async function sendTexts(docId, items) {
  tried.add(docId) // 正在看的图自己会交，后台不用再读
  const { data } = await api.put(`/equipment/docs/${docId}/cad-text`, { items }, { silent: true, timeout: 120000 })
  return data
}

// rows()：现在的资料列表（会刷新，每次重新取）；alive()：窗口还开着；done(id, 状态)。一份一份来
export async function readUnread(rows, alive, done) {
  if (!matchMedia('(pointer: fine)').matches) return // 手机费流量、费电
  while (alive()) {
    const row = rows().find(r => r.text_status === 'unread' && r.size <= MAX_BACKGROUND && !tried.has(r.id))
    if (!row) return
    const wanted = () => alive() && rows().some(r => r.id === row.id && r.text_status === 'unread')
    tried.add(row.id)
    try {
      // 走预览，不走下载：下载原件要单独的权限，还会记一条「导出」
      const { data: open } = await api.post(`/equipment/docs/${row.id}/preview`, null, { silent: true })
      const res = await fetch(open.url)
      if (!res.ok) throw new Error('HTTP ' + res.status)
      const data = await res.arrayBuffer()
      const { readTexts } = await import('./cad')
      const items = await readTexts(row.filename, data, wanted)
      if (items) done(row.id, (await sendTexts(row.id, items)).text_status)
      else tried.delete(row.id) // 窗口关了：下次再读
    } catch (error) {
      console.warn('CAD text', row.filename, error)
    }
  }
}
