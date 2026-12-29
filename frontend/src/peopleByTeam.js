// 选人下拉按班组分组：本车间的在前（first 班组排最前），别的车间的在后面并标出车间名（借调、支援才选他们）
export function peopleByTeam(auth, list, noTeam, first = null) {
  const groups = new Map()
  for (const w of list) {
    const here = auth.isHere(w)
    const key = w.team_id ? `t${w.team_id}` : `d${here ? '' : w.department_id}`
    if (!groups.has(key)) {
      const label = w.team_id ? auth.teamLabel(w.team_id) : [here ? '' : auth.deptName(w.department_id), noTeam].filter(Boolean).join(' · ')
      groups.set(key, { label, here, team: w.team_id, list: [] })
    }
    groups.get(key).list.push(w)
  }
  const rank = (g) => (g.team && g.team === first ? 0 : g.here ? 1 : 2)
  return [...groups.values()].sort((a, b) => rank(a) - rank(b) || (a.team ?? 1e9) - (b.team ?? 1e9))
}
