import dayjs from 'dayjs'

export const planInput = (plan) => ({ mode: plan?.mode || 'normal', days: plan?.days ?? 30 })
export const planBody = (plan) => ({ mode: plan?.mode || 'normal', days: plan?.mode === 'duration' ? plan.days : null })
export const isMaintenancePlan = (plan) => ['monthly', 'annual'].includes(plan?.mode)
export const validWorkPlan = (plan) => plan?.mode !== 'duration' || (Number.isInteger(plan.days) && plan.days >= 1 && plan.days <= 3650)


export function workPlanText(plan, t) {
  if (!plan || plan.mode === 'normal') return t('workPlan.modes.normal')
  const until = plan.due_on || (plan.due_at ? dayjs(plan.due_at).subtract(1, 'millisecond').format('YYYY-MM-DD') : '')
  if (plan.mode === 'duration') return t('workPlan.durationTag', { n: plan.days, date: until })
  const kind = t('workPlan.' + plan.mode)
  if (!plan.starts_on && !plan.starts_at) return t('workPlan.waitTag', { kind })
  return t('workPlan.windowTag', { kind, start: plan.starts_on || dayjs(plan.starts_at).format('YYYY-MM-DD'), end: until })
}
