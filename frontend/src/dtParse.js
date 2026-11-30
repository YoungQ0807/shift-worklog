// 电脑上时间框的「数字快速输入」（用户 2026-11-29 要求）：只打数字就认出日期时间，例如
//   11300810      → 今年 11-30 08:10（8 位：月日时分）
//   202611300810  → 2026-11-30 08:10（12 位，带年份；10 位 = 两位年份）
//   0810          → 今天 08:10（4 位：时分）
//   11-30 8:10、11.30 8.10、30.11. 08:10 这类带分隔符的也认
// 规则：不写年份 → 今年；离今天超过半年、而去年 / 明年那天在两个月以内时用那一年（1 月初补录去年 12-30、12 月预订明年 1 月）；
// 前两位是「月日」还是「日月」：有一个大于 12 就按能成立的那种；两种都说得通时，塞语界面按「日月」（30.11.），中文 / 英文按「月日」。
// 返回 { date: dayjs }，或 { error: true }（看起来是快速输入但日期 / 时间不对），或 null（不是快速输入，交给原来的选择框自己处理）。
import dayjs from 'dayjs'

const SEP = /^[\d\s\-/.:,]+$/ // 只有数字和分隔符才当快速输入

function build(y, mo, d, h, mi) {
  if (mo < 1 || mo > 12 || d < 1 || h > 23 || mi > 59) return null
  const date = dayjs(new Date(y, mo - 1, d, h, mi))
  return date.month() === mo - 1 && date.date() === d ? date : null // 2 月 30 日这类不存在的日期
}

// 两个数是「月日」还是「日月」
function monthDay(a, b, dayFirst) {
  if (a > 12 && b <= 12) return [b, a]
  if (b > 12 && a <= 12) return [a, b]
  return dayFirst ? [b, a] : [a, b]
}

function withYear(year, a, b, h, mi, dayFirst, now) {
  const [mo, d] = monthDay(a, b, dayFirst)
  if (year !== null) return build(year < 100 ? 2000 + year : year, mo, d, h, mi)
  // 没写年份：默认今年；只有今年的这一天离今天超过半年、而去年 / 明年的同一天在两个月以内时才换那一年
  // （1 月初补录去年 12-30、12 月预订明年 1 月；11 月补填 5 月的事还是今年 5 月）
  const days = (c) => Math.abs(c.diff(now, 'day'))
  const cur = build(now.year(), mo, d, h, mi)
  if (cur && days(cur) <= 183) return cur
  for (const y of [now.year() - 1, now.year() + 1]) {
    const c = build(y, mo, d, h, mi)
    if (c && days(c) <= 62) return c
  }
  return cur || build(now.year() - 1, mo, d, h, mi) || build(now.year() + 1, mo, d, h, mi) // 2 月 29 日这类今年没有的
}

export function parseQuick(text, { dayFirst = false, now = dayjs() } = {}) {
  const s = String(text || '').trim()
  if (!s || !SEP.test(s)) return null
  const nums = s.match(/\d+/g) || []
  const n = (x) => Number(x)
  let r
  if (nums.length === 1) {
    const t = nums[0]
    if (t.length === 4) r = build(now.year(), now.month() + 1, now.date(), n(t.slice(0, 2)), n(t.slice(2)))
    else if (t.length === 8) r = withYear(null, n(t.slice(0, 2)), n(t.slice(2, 4)), n(t.slice(4, 6)), n(t.slice(6)), dayFirst, now)
    else if (t.length === 10) r = withYear(n(t.slice(0, 2)), n(t.slice(2, 4)), n(t.slice(4, 6)), n(t.slice(6, 8)), n(t.slice(8)), dayFirst, now)
    else if (t.length === 12) r = withYear(n(t.slice(0, 4)), n(t.slice(4, 6)), n(t.slice(6, 8)), n(t.slice(8, 10)), n(t.slice(10)), dayFirst, now)
    else return { error: true }
  } else {
    let parts = nums
    // 「11-30 0810」：最后一段 4 位 = 时分
    if (parts.length >= 3 && parts[parts.length - 1].length === 4) {
      const hm = parts[parts.length - 1]
      parts = [...parts.slice(0, -1), hm.slice(0, 2), hm.slice(2)]
    }
    if (parts.some((p) => p.length > 4)) return { error: true }
    const v = parts.map(n)
    if (parts.length === 2) r = build(now.year(), now.month() + 1, now.date(), v[0], v[1]) // 8:10 → 今天
    else if (parts.length === 4) r = withYear(null, v[0], v[1], v[2], v[3], dayFirst, now)
    else if (parts.length === 5) {
      // 年份写在前面（2026-11-30 8:10）或后面（30.11.2026 8:10）
      // 两位年份分不出来时：塞语习惯写在后面（30.11.26），中文 / 英文写在前面（26-11-30）
      const yearFirst = parts[0].length === 4 || (parts[2].length !== 4 && !dayFirst)
      r = yearFirst ? withYear(v[0], v[1], v[2], v[3], v[4], dayFirst, now) : withYear(v[2], v[0], v[1], v[3], v[4], dayFirst, now)
    } else return { error: true }
  }
  return r ? { date: r } : { error: true }
}
