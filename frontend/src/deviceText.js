// 留痕里的任务设备：记录里只有 id，编号和部件名由服务器随记录带回（操作记录页、任务的修改记录共用）
export const DEVICE_FIELDS = ['devices', 'equipment_ids', 'equipment_id']

/** value 是解析后的旧值 / 新值；names = { equipment_codes, part_names }，查不到的写「#id」 */
export function deviceText(value, names, t) {
  const code = (id) => names?.equipment_codes?.[id] || '#' + id
  const list = Array.isArray(value) ? value : value == null || value === '' ? [] : [value]
  return list.map((d) => {
    if (d == null || typeof d !== 'object') return code(d)
    // 检查结果：编号（检查结果 · 部件 · 故障类别），没填的不写
    const info = [d.result && t('devres.' + d.result), d.part_id && (names?.part_names?.[d.part_id] || '#' + d.part_id),
      d.fault_category && t('parts.categories.' + d.fault_category)].filter(Boolean).join(' · ')
    return code(d.equipment_id) + (info ? `（${info}）` : '')
  }).join('、') || '∅'
}
