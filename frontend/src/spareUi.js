import { ElMessage } from 'element-plus'
import { net } from './net'
import { localText } from './i18n'

export const spareName = (part) => part ? localText(part.name || {}, part.source_lang).text : ''
export const qty = (n) => Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
export const quantityPrecision = (unit) => ['piece', 'set'].includes(unit) ? 0 : 3
export function requireStockOnline(t) {
  if (!navigator.onLine || !net.online) { ElMessage.warning(t('spare.online')); return false }
  return true
}
export const asItems = (data) => Array.isArray(data) ? data : data?.items || []
