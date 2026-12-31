// 备件 / 设备部件的「旧值 → 新值」：保存前对比、撤销前说明共用（操作记录页另有 auditFormat.js）。
// changes 的结构同后端 change_undo.describe：[{ field, lang?, old, new }]，设备 { field: 'equipment', removed, added }，图片 { field: 'photo' }
import { qty, spareEquipmentLabel, visibleSpareNote } from './spareUi'

const LABELS = {
  spare: { code: 'spare.code', name: 'spare.name', model: 'spare.model', technical_parameters: 'spare.technicalParameters',
    manufacturer: 'spare.manufacturer', order_number: 'spare.orderNumber', unit: 'spare.unit', minimum_qty: 'spare.minimum',
    equipment: 'spare.equipment', note: 'spare.note', is_active: 'spare.enabled', no_part_note: 'spare.noPartNote',
    source_lang: 'guard.sourceLang', photo: 'guard.photo' },
  part: { name: 'eq.name', model: 'parts.model', manufacturer: 'parts.maker', quantity: 'parts.quantity', no_spare: 'parts.noSpare',
    is_active: 'spare.enabled', sort_order: 'guard.sortOrder', photo: 'guard.photo' },
}

/** 整理成可以直接显示的行：{ label, old, now } / { label, removed: [文字], added: [文字] } / { label, text } */
export function changeRows(kind, changes, t) {
  const value = (field, v) => {
    if (typeof v === 'boolean') return t(v ? 'common.yes' : 'common.no')
    if (v == null || v === '') return t('guard.empty')
    if (field === 'unit') return t('spare.units.' + v)
    if (field === 'minimum_qty') return qty(v)
    if (field === 'source_lang') return t('guard.langs.' + v)
    return String(v)
  }
  const machine = e => e ? spareEquipmentLabel(e) : t('spare.alert.explain.unknownEquipment')
  const rows = []
  for (const c of changes || []) {
    const key = LABELS[kind][c.field]
    if (!key) continue
    const label = t(key) + (c.lang ? `（${t('guard.langs.' + c.lang)}）` : '')
    if (c.field === 'photo') { rows.push({ label, text: t('guard.photoChanged') }); continue }
    if (c.field === 'equipment') { rows.push({ label, removed: c.removed.map(machine), added: c.added.map(machine) }); continue }
    const text = c.field === 'note' ? visibleSpareNote : v => v
    const old = value(c.field, text(c.old)), now = value(c.field, text(c.new))
    if (old !== now) rows.push({ label, old, now })
  }
  return rows
}

/** 逐语言比较名称 / 备注，只列变化的 */
export const triChanges = (field, old, now) => ['zh', 'sr', 'en']
  .filter(lang => (old?.[lang] || '') !== (now?.[lang] || ''))
  .map(lang => ({ field, lang, old: old?.[lang] || '', new: now?.[lang] || '' }))
