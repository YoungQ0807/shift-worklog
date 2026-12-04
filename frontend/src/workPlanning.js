import dayjs from 'dayjs'

// Keep cached drafts and history readable after annual shutdowns were merged into monthly shutdowns.
export const planMode = (plan) => plan?.mode === 'annual' ? 'monthly' : plan?.mode || 'normal'
export const planInput = (plan) => ({ mode: planMode(plan), days: plan?.days ?? 30 })
export const planBody = (plan) => ({ mode: planMode(plan), days: planMode(plan) === 'duration' ? plan.days : null })
export const isMaintenancePlan = (plan) => planMode(plan) === 'monthly'
export const validWorkPlan = (plan) => plan?.mode !== 'duration' || (Number.isInteger(plan.days) && plan.days >= 1 && plan.days <= 3650)


export function workPlanText(plan, t) {
  if (!plan || plan.mode === 'normal') return t('workPlan.modes.normal')
  const until = plan.due_on || (plan.due_at ? dayjs(plan.due_at).subtract(1, 'millisecond').format('YYYY-MM-DD') : '')
  if (plan.mode === 'duration') return t('workPlan.durationTag', { n: plan.days, date: until })
  const kind = t('workPlan.monthly')
  if (!plan.starts_on && !plan.starts_at) return t('workPlan.waitTag', { kind })
  const start = (plan.starts_local || dayjs(plan.starts_at).format('YYYY-MM-DDTHH:mm')).replace('T', ' ')
  const end = (plan.due_local || dayjs(plan.due_at).format('YYYY-MM-DDTHH:mm')).replace('T', ' ')
  return t('workPlan.windowTag', { kind, start, end })
}
