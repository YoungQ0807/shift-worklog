// 「撤销本次修改」：只记最近一次保存，在当前页面一直可用，离开或刷新后消失（用户 2026-12-28）。显示在 components/UndoBar.vue
import { nextTick, reactive } from 'vue'
import { useZIndex } from 'element-plus'

// current = { kind: 'spare' | 'part', id, change, label, photo }；done：撤销成功的次数，列表监听它来刷新
export const undo = reactive({ current: null, zIndex: 0, done: 0 })

/** 保存成功后调用；response 里没有编号 = 什么都没改，保留原来的 */
export function offerUndo(kind, id, response, label) {
  const change = response.headers['x-change-id']
  if (change) undo.current = { kind, id, change, label, photo: false }
}
export function clearUndo() { undo.current = null }
/** 图片改了：图片不能撤销。和刚才的保存是同一次就注明；单独改图片时，最近一次修改已经不是原来那次 */
export function photoSaved(sameSave) {
  if (!sameSave) clearUndo()
  else if (undo.current) undo.current.photo = true
}
/** 抽屉打开后、编辑窗口关掉后，把撤销条放到它们上面 */
export async function raiseUndo() {
  await nextTick()
  undo.zIndex = useZIndex().nextZIndex()
}
