// 型号、厂家算不算对得上：和后端 app/part_match.py（norm / same）、app/spare_service.py（BLANK_VALUES）同一套规则，
// 只用来决定修改窗口里的红色提示要不要显示。后端改了规则，这里要跟着改。
const BLANK = ['', '-', '—', 'n/a', '未知', '待确认', '未填写']
const SPACE = '(?:(?!\\ufeff)[\\s\\x1c-\\x1f\\x85])+' // 和 Python 的空白字符一致
const ENDS = new RegExp(`^${SPACE}|${SPACE}$`, 'g'), ALL = new RegExp(SPACE, 'g')
const lower = value => String(value ?? '').toUpperCase().toLowerCase().replaceAll('ς', 'σ')

export const isBlank = value => BLANK.includes(lower(value).replace(ENDS, ''))
/** 不分大小写、去掉所有空白；占位词算没填，返回 '' */
export const norm = value => isBlank(value) ? '' : lower(value).replace(ALL, '')

/** 部件没填厂家时只看型号 */
export const makerMatches = (partMaker, spareMaker) => !norm(partMaker) || norm(partMaker) === norm(spareMaker)

/** 设备部件和备件对得上：型号一样，厂家也对得上 */
export const partMatches = (part, spare) => !!norm(part.model) && norm(part.model) === norm(spare.model)
  && makerMatches(part.manufacturer, spare.manufacturer)
