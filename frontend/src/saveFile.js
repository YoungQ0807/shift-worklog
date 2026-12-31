// 把浏览器里生成 / 下载好的文件存下来，所有下载都走这里。
// 电脑和手机浏览器：点一个带 download 的链接。安卓 App：WebView 自己不会下载，blob: 地址交给手机浏览器也打不开，
// 所以分段把内容传给 App（1.0.5 起，mobile 的 FileSaver.java），存进手机「下载/MICA」，再问要不要打开。
// 嵌在系统里的三个独立页面（WinCC、两张拓扑图）用 window.top.__wrSave，main.js 里挂上，只有在 App 里才有。
import { ElMessage, ElMessageBox } from 'element-plus'
import { confirmBox } from './confirm'
import { i18n } from './i18n'
import { inApp } from './nativeApp'

const CHUNK = 768 * 1024 // 3 的倍数，每段 base64 末尾没有补位

const base64 = (blob) => new Promise((ok, no) => {
  const r = new FileReader()
  r.onload = () => ok(String(r.result).split(',')[1] || '')
  r.onerror = () => no(r.error)
  r.readAsDataURL(blob)
})

function viaLink(blob, name) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 60000)
}

const canSave = () => typeof window.WorkRecordNative?.saveBegin === 'function'
/** 先问能不能存，免得白等下载：1.0.4 和更旧的 App 没有这个功能，提示去更新 */
export function checkSave() {
  if (!inApp || canSave()) return true
  ElMessageBox.alert(i18n.global.t('mapp.saveNeedUpdate'), { type: 'warning' }).catch(() => {})
  return false
}

let queue = Promise.resolve() // App 一次只存一个文件，连着点几个就排队

async function viaApp(blob, name) {
  const { t } = i18n.global
  const app = window.WorkRecordNative
  const tip = blob.size > 5 * CHUNK ? ElMessage({ message: t('mapp.saving'), type: 'info', duration: 0 }) : null
  const step = (err) => { if (err) throw new Error(err) }
  try {
    step(app.saveBegin(name, (blob.type || '').split(';')[0]))
    for (let i = 0; i < blob.size; i += CHUNK) step(app.saveChunk(await base64(blob.slice(i, i + CHUNK))))
    const file = JSON.parse(app.saveEnd())
    step(file.error)
    return file
  } catch (e) {
    app.saveAbort()
    ElMessage.error(t('mapp.saveFailed', { m: e?.message || '—' }))
    return null
  } finally {
    tip?.close()
  }
}

async function askOpen(file) {
  const { t } = i18n.global
  const open = await confirmBox(t(file.shared ? 'mapp.saved' : 'mapp.savedInApp', { n: file.name }),
    { type: 'success', confirmButtonText: t('mapp.openFile'), cancelButtonText: t('common.close') }).then(() => true, () => false)
  if (open && !window.WorkRecordNative.openSaved(file.id)) ElMessage.warning(t('mapp.noViewer'))
}

/** 存一个文件。返回 false = 没存成（已经提示过）；存好就返回，不等用户关掉「要不要打开」 */
export async function saveBlob(blob, name) {
  if (!inApp) { viaLink(blob, name); return true }
  if (!checkSave()) return false
  const job = queue.then(() => viaApp(blob, name))
  queue = job
  const file = await job
  if (file) askOpen(file)
  return !!file
}

/** 给嵌入页面用：没存成就抛错。它们删除、覆盖之前先下载备份，备份没存成必须停下来 */
export async function saveOrThrow(blob, name) {
  if (!await saveBlob(blob, name)) throw new Error(i18n.global.t('mapp.notSaved'))
}
