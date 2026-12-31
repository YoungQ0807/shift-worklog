// 操作记录的文字：字段名、取值、改动前后（操作记录页和「操作详情」共用）。
// 查不到名称的字段不把程序里的英文键显示出来：详情里算进「另有 n 项技术数据」。
import dayjs from 'dayjs'
import { DEVICE_FIELDS, deviceText } from './deviceText'
import { fmtFull } from './format'
import { localName, personName } from './i18n'
import { shortEntry } from './cycle'
import { workPlanText } from './workPlanning'

// 只给程序用、对人没有意义的
const SKIP = new Set(['source_lang', 'leftover_source_lang', 'discard_reason_lang', 'reply_lang', 'client_id'])
// 只说改没改，不显示内容（密码、内部标记、服务器上的文件名）
const OPAQUE = new Set(['default_password', 'ack_signature', 'avatar', 'photo', 'photo_path', 'api_key', 'secret'])
// 字段 → 名称表（后端 /audit/detail 的 names）
const REF = {
  worker: ['worker_id', 'worker_ids', 'lead_worker_id', 'lead_worker', 'workers', 'lead'],
  user: ['confirmed_by', 'discarded_by', 'resolved_by', 'requested_by', 'handled_by', 'created_by', 'updated_by', 'user_id'],
  team: ['team_id', 'origin_team_id', 'to_team', 'from_team_id', 'to_team_id', 'default_team_id'],
  department: ['department_id'], workshop: ['workshop_id'], plant: ['plant_id', 'plant'], role: ['role_id'],
  spare: ['spare_id', 'keep'], project: ['project_id'], point: ['point_ids'],
  task: ['task_id', 'source_task_id', 'from_task_id', 'to_task_id'], part: ['part_id', 'equipment_part_id'],
}
const REF_OF = Object.fromEntries(Object.entries(REF).flatMap(([kind, fields]) => fields.map((f) => [f, kind])))
const LANG_FIELDS = new Set(['lang', 'alert_lang', 'alarm_lang', 'content_lang', 'detected', 'recorded', 'approved_langs', 'translation'])
const isObj = (v) => v != null && typeof v === 'object' && !Array.isArray(v)

// 人写的文字：原样显示，「false」「[1]」这样的型号、备注不能当成程序的值
const TEXT = /^(model|manufacturer|technical_parameters|order_number|code|problem|reply|username|full_name|employee_no|log|unit)$|^(name|note|title|content|leftover|discard_reason)(_|$)|^\[/
export function parseValue(v, f) {
  if (v == null || typeof v !== 'string') return v ?? null
  if (v === 'true' || v === 'false') return TEXT.test(f || '') ? v : v === 'true'
  if (/^"\d{4}-\d{2}-\d{2}.*"$/.test(v)) return v.slice(1, -1) // 时间存库时带引号
  // 数字保持原来的写法（型号「1.00」、很长的编号不能变）；只解析对象和列表
  if (!/^[[{]/.test(v) || (f && TEXT.test(f) && !v.startsWith('{'))) return v
  try { return JSON.parse(v) } catch { return v }
}

export function useAuditFormat({ t, te, auth }) {
  const known = (key, ...args) => (te(key) ? t(key, ...args) : null)

  /** 字段的名称；没有名称时返回 null */
  function label(f, entity) {
    f = String(f)
    const m = /^(content|leftover|discard_reason)_(zh|sr|en)$/.exec(f)
    if (m) return `${t('tr.fields.' + m[1])}（${t('log.val.lang.' + m[2])}）`
    if (f.startsWith('perm:')) return known('rp.perms.' + f.slice(5).replace('.', '_')) // 角色权限的某一项
    if (entity === 'role' && f.includes('.')) return known('rp.perms.' + f.replace('.', '_'))
    if (DEVICE_FIELDS.includes(f)) return t('log.field.devices')
    if (entity === 'experience_card') {
      if (f === 'card_status') return t('rcard.status')
      if (['phenomenon', 'cause', 'action', 'result'].includes(f)) return t('rcard.' + f)
    }
    if (f === 'kind' && entity !== 'inspection') return entity === 'task' ? t('task.kind') : t('log.field.type')
    if (entity === 'wincc_screen_check' && f === 'item_id') return t('log.field.check_item')
    if (/topology$/.test(entity || '') && te('topo.cf.' + f)) return t('topo.cf.' + f)
    return known('log.field.' + f) ?? known('topo.cf.' + f)
      ?? (/[^\x20-\x7e]| |^\[.*\]$/.test(f) ? f.replace(/^\[(.*)\]$/, '$1') : null) // 表格的列名、名册的自定义列：本来就是人写的
  }

  function ref(kind, v, names) {
    if (Array.isArray(v)) return v.map((x) => ref(kind, x, names)).join('、') || '∅'
    if (isObj(v)) return null
    const name = names?.[kind]?.[v]
    if (name) return ['worker', 'user'].includes(kind) ? personName(name) : ['task', 'project'].includes(kind) ? `#${v} ${name}` : name
    if (kind === 'team') { const n = localName(auth.teamById(Number(v))); if (n) return n }
    return /^\d+$/.test(String(v)) ? '#' + v : personName(String(v))
  }

  function enumText(f, v, entity) {
    const k = `${v}`
    if (!/^[\w-]+$/.test(k)) return null
    if (entity === 'inspection' && f === 'kind') { const n = known('insp.kinds.' + k); if (n) return n }
    const own = known(`log.val.${entity}_${f}.${k}`)
    if (own) return own
    if (f === 'status') {
      const from = { task: 'status', attendance: 'att.st', feedback: 'fb.status', spare_issue: 'spare.alert.statuses', experience_card: 'rcard.st', project: 'status' }[entity]
      return from ? known(`${from}.${k}`) : null
    }
    if (f === 'kind') return known({ task: 'task.kinds', spare_movement: 'spare.kinds', feedback: 'fb.kind', equipment_doc: 'docs.kinds' }[entity] + '.' + k) ?? known('log.val.period.' + k)
    if (f === 'card_status') return known('rcard.st.' + k)
    if (f === 'fault_source') return known('snap.src.' + k)
    if (f === 'role' && entity === 'user') return known('users.' + k)
    if (f === 'role' && entity === 'equipment') return known('epts.' + k)
    if (['shift_kind', 'shift_kinds', 'shift'].includes(f)) return known('shift.' + k)
    if (['fault_category', 'default_fault_category'].includes(f)) return known('parts.categories.' + k)
    if (f === 'category' && entity === 'spare_issue') return known('spare.alert.categories.' + k)
    if (f === 'unit' && /^spare/.test(entity)) return known('spare.units.' + k)
    if (f === 'origin') return known('log.val.source.' + k)
    if (['api_key', 'secret', 'url'].includes(f)) return known('log.val.changed.' + k)
    if (LANG_FIELDS.has(f)) return known('log.val.lang.' + k)
    return known(`log.val.${f}.${k}`)
  }

  /** ctx: { entity, names, full, omitted }；full = 不截断，omitted.n 累计没有名称、没显示的项数 */
  function value(f, raw, ctx) {
    const v = raw
    const { entity, names } = ctx
    if (DEVICE_FIELDS.includes(f) && !(Array.isArray(v) && v.some((x) => typeof x === 'string' && !/^\d+$/.test(x)))) return deviceText(v, names, t)
    if (v == null || v === '') return '∅'
    if (f === 'weekdays') return [v].flat().map((x) => t(`insp.wd[${x}]`)).join('、') || '∅'
    if (OPAQUE.has(f)) return known('log.val.changed.' + v) ?? t('log.ui.set')
    if ((f?.startsWith?.('perm:') || (entity === 'role' && f?.includes?.('.'))) && te(`rp.scopes.${v}`)) return t(`rp.scopes.${v}`)
    if (f === 'pattern' && Array.isArray(v)) return v.map((k) => shortEntry(k, t)).join(' ')
    if (f === 'schedule' && isObj(v)) { // 员工排班变更：从哪天起 · 班组 · 跟班组 / 个人循环
      const team = v.team_id ? ref('team', v.team_id, names) : t('ws.noTeam')
      const how = v.pattern ? `${t('ws.personal')} ${v.pattern.map((k) => shortEntry(k, t)).join(' ')}` : t('ws.follow')
      const more = v.pattern ? [(v.start ?? v.cycle_start) && `${t('log.field.cycle_start')} ${v.start ?? v.cycle_start}`, v.holiday_off && t('log.field.holiday_off')] : []
      return [v.from <= '2000-01-01' ? t('ws.since') : v.from, team, how, ...more].filter(Boolean).join(' · ')
    }
    if (f === 'work_plan' && isObj(v)) return workPlanText(v, t)
    if (f === 'work_periods' && typeof v === 'string') return v.replace(/: \*$/, `: ${t('seg.full')}`).replace(/-…/g, `–${t('seg.toEnd')}`)
    if (f === 'wincc_points' && Array.isArray(v)) { // 设备关联的测点：位号（用途 · 部件）
      return v.map((x) => `${x.point}（${[t('epts.' + x.role), x.part].filter(Boolean).join(' · ')}）`).join('、') || '∅'
    }
    if (typeof v === 'boolean') return v ? t('common.yes') : t('common.no')
    if (['team_shift', 'shift'].includes(f) && /^\d{4}-\d{2}-\d{2} \w+$/.test(String(v))) {
      const [d, k] = String(v).split(' ')
      return `${d} ${known('shift.' + k) ?? k}`
    }
    if (f === 'missing_fields' && Array.isArray(v)) return v.map((x) => spareField(x)).join('、') || '∅'
    if (f === 'fields' && Array.isArray(v)) return v.map((x) => label(x, entity)).filter(Boolean).join('、') || '∅'
    if (f === 'raw' && isObj(v)) return object(v, ctx)
    if (REF_OF[f] && !isObj(v) && !(Array.isArray(v) && v.some(isObj))) return ref(REF_OF[f], v, names)
    if (Array.isArray(v)) return v.map((x) => (isObj(x) ? `（${object(x, ctx)}）` : value(f, x, ctx))).join('、') || '∅'
    if (isObj(v)) return object(v, ctx)
    if (f === 'expires_at' && /^\d{9,}$/.test(v)) return fmtFull(dayjs(v > 1e11 ? Number(v) : v * 1000).format('YYYY-MM-DDTHH:mm:ss'))
    const text = enumText(f, v, entity)
    if (text) return text
    const s = String(v)
    if (/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}/.test(s) && dayjs(s.replace(' ', 'T')).isValid()) return fmtFull(s.replace(' ', 'T'))
    return !ctx.full && s.length > 80 ? s.slice(0, 80) + '…' : s
  }
  function object(o, ctx) {
    return Object.entries(o).filter(([k]) => !SKIP.has(k)).map(([k, x]) => {
      const name = label(k, ctx.entity)
      if (name == null) { if (ctx.omitted) ctx.omitted.n++; return null }
      return x == null || x === '' ? null : `${name}: ${value(k, x, ctx)}`
    }).filter(Boolean).join('；') || '∅'
  }
  function spareField(x) {
    return { model: t('spare.model'), manufacturer: t('spare.manufacturer'), technical_parameters: t('spare.technicalParameters'), equipment: t('spare.equipment') }[x] ?? x
  }

  /** 一条记录的全部改动：[{ label, old, new }]；没有前后对比的（创建、统计）只有 new */
  function lines(r, ctx) {
    if (r.field && SKIP.has(r.field)) return []
    const f = r.field || (r.entity === 'wincc_screen_check' ? 'result' : null)
    const old = parseValue(r.old_value, f), now = parseValue(r.new_value, f)
    const c = { ...ctx, entity: r.entity }
    const out = []
    const skip = () => { if (c.omitted) c.omitted.n++ }
    const push = (f, a, b, both) => {
      const name = label(f, r.entity)
      if (name == null) return skip()
      out.push({ label: name, old: both ? value(f, a, c) : null, new: value(f, b, c) })
    }
    if (f && !(isObj(old) || isObj(now)) || ['schedule', 'work_plan'].includes(f)) {
      // 密码、地址这类服务器不给内容，前后都是空：只说改过
      if (OPAQUE.has(f) || (old == null && now == null)) {
        const state = known(`log.val.changed.${now}`) ?? t('log.val.changed.' + (now == null && old != null ? 'cleared' : 'changed'))
        out.push({ label: label(f, r.entity) ?? t('log.ui.other'), old: null, new: state })
      } else push(f, old, now, true)
    } else if (r.action === 'merge' && isObj(old) && isObj(now)) { // 旧值是合并方案、新值是结果，不是同一样东西的前后，不能对比
      for (const [k, x] of Object.entries({ ...old, ...now })) if (!SKIP.has(k) && x != null && x !== '') push(k, null, x, false)
    } else if (isObj(old) || isObj(now)) {
      const both = isObj(old) && isObj(now)
      for (const k of new Set([...Object.keys(isObj(old) ? old : {}), ...Object.keys(isObj(now) ? now : {})])) {
        if (SKIP.has(k)) continue
        const a = old?.[k], b = now?.[k]
        if (both ? JSON.stringify(a) === JSON.stringify(b) : (a ?? b) == null || (a ?? b) === '') continue
        if (both) push(k, a, b, true)
        else push(k, null, isObj(old) ? a : b, false)
      }
      if (!isObj(old) && old != null && old !== '') out.push({ label: t('log.ui.before'), old: null, new: value('', old, c) })
      if (!isObj(now) && now != null && now !== '') out.push({ label: t('log.ui.after'), old: null, new: value('', now, c) })
    } else if (old != null || now != null) {
      out.push({ label: t('log.ui.value'), old: old != null && now != null ? value('', old, c) : null, new: value('', now ?? old, c) })
    }
    for (const [k, x] of Object.entries(r.extra || {})) {
      if (SKIP.has(k) || x == null || x === '') continue
      const name = label(k, r.entity)
      if (name == null) skip()
      else out.push({ label: name, old: null, new: value(k, x, c) })
    }
    return out
  }
  return { label, value, lines }
}
