import { ElMessage } from 'element-plus'
import { net } from './net'
import { localText } from './i18n'

export const spareName = (part) => part ? localText(part.name || {}, part.source_lang).text : ''
const plcMetadataStart = (value) => /(?:^|\r?\n)\[PLC_CATALOG_META_V1\]/.exec(value)
export function visibleSpareNote(value, sourceLang) {
  if (value && typeof value === 'object') {
    const notes = Object.fromEntries(['zh', 'sr', 'en'].map(lang => [lang, visibleSpareNote(value[lang])]))
    return localText(notes, sourceLang).text
  }
  const text = value == null ? '' : String(value)
  const marker = plcMetadataStart(text)
  return marker ? text.slice(0, marker.index) : text
}
export function noteWithMetadata(editedNote, originalNote) {
  const original = originalNote == null ? '' : String(originalNote)
  const marker = plcMetadataStart(original)
  if (!marker) return editedNote
  const human = visibleSpareNote(editedNote)
  const suffix = original.slice(marker.index)
  return human + (human && suffix.startsWith('[PLC_CATALOG_META_V1]') ? '\n' : '') + suffix
}
export const spareEquipmentLabel = (item) => {
  if (!item) return ''
  const area = typeof item.area === 'string' ? item.area : localText(item.area || {}, item.source_lang).text
  return [area, item.code, localText(item.name || {}, item.source_lang).text].filter(Boolean).join(' · ')
}
export const qty = (n) => Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 3 })
export const quantityPrecision = (unit) => ['piece', 'set'].includes(unit) ? 0 : 3
export function requireStockOnline(t) {
  if (!navigator.onLine || !net.online) { ElMessage.warning(t('spare.online')); return false }
  return true
}
export const asItems = (data) => Array.isArray(data) ? data : data?.items || []
