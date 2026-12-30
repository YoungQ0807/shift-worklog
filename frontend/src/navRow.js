// 顶栏和车间栏：固定按钮（运营总览、系统管理、MPP MES、全厂）插到厂部 / 车间按钮之间。
// 系统管理员在「系统管理 → 厂部」改名、隐藏、调位置。index 空 = 默认位置。

export const DEFAULT_INDEX = { overview: 0, ask: 8999, admin: 9000, mes: 0, whole: 1 }

/** dynamic：[{key, …}]；fixedKeys：这一排的固定按钮。返回整排顺序（隐藏的也在，由调用处过滤）。 */
export function navRow(dynamic, fixedKeys, settings) {
  const at = (k) => settings[k]?.index ?? DEFAULT_INDEX[k]
  const row = [...dynamic]
  for (const key of [...fixedKeys].sort((a, b) => at(a) - at(b))) {
    row.splice(Math.min(at(key), row.length), 0, { key, fixed: true })
  }
  return row
}

/** 按整排现在的样子算出每个固定按钮要存的位置。排在最后的存大数：以后添加厂部 / 车间时它仍在最后。 */
export function indexesOf(row) {
  const out = {}
  row.forEach((x, i) => {
    if (x.fixed) out[x.key] = row.slice(i + 1).every((y) => y.fixed) ? 9000 + i : i
  })
  return out
}

export const fixedName = (settings, key, locale) => settings[key]?.[`name_${locale}`] || ''
