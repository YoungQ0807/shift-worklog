<script setup>
import { useI18n } from 'vue-i18n'
import { useAuth } from '../stores/auth'
import { localName } from '../i18n'
import WhyPanel from './WhyPanel.vue'

defineProps({ days: { type: Array, required: true } })
const auth = useAuth()
const { t } = useI18n()
const label = key => t('shiftPreview.' + key)
const name = id => id ? localName(auth.teamById(id)) : label('noTarget')
const names = ids => ids.map(name).join(' + ') || '—'
function alerts(slot) {
  const a = slot.before.alerts, b = slot.after.alerts
  return [...new Set([...b, ...a])].map(code => ({
    code, state: !a.includes(code) ? 'added' : b.includes(code) ? 'existing' : 'resolved',
  }))
}
const dutyLabel = kind => t((['day', 'middle', 'night'].includes(kind) ? 'shift.' : 'att.st.') + kind)
function assignment(x) {
  return t('shift.' + x.kind) + (x.raw === 'off' && x.kind !== 'off' ? ' · ' + label('members') : '')
}
</script>

<template>
  <section class="impact">
    <p>{{ label('intro') }}</p>
    <article v-for="d in days" :key="d.day">
      <h3>{{ label('slot') }} · {{ d.day }}</h3>
      <div v-for="(a,i) in d.after" :key="a.team" class="assignment">
        <b>{{ name(a.team) }}</b> · {{ assignment(d.before[i]) }} → {{ assignment(a) }}
        <div v-if="a.hours || d.before[i].hours" class="times">
          <template v-for="(item,j) in [d.before[i],a]" :key="j">
            <span v-if="j"> → </span>
            <span v-if="!item.hours">{{ assignment(item) }}</span>
            <span v-else>{{ item.hours.map(pair => pair.map(x => x.replace('T',' ')).join(' – ')).join(' / ') }}</span>
          </template>
          <div v-if="a.handover">{{ label('next') }} · {{ a.handover.day }} {{ t('shift.' + a.handover.kind) }} · {{ name(a.handover.team) }}</div>
        </div>
      </div>
      <div v-for="s in d.slots" :key="s.kind" class="slot">
        <header><b>{{ t('shift.' + s.kind) }}</b> <strong>{{ s.before.count }} → {{ s.after.count }}</strong></header>
        <div>{{ names(s.before.teams) }} → {{ names(s.after.teams) }}</div>
        <div v-if="s.before.guests.length || s.after.guests.length">{{ label('guests') }} · {{ s.before.guests.join(', ') || '—' }} → {{ s.after.guests.join(', ') || '—' }}</div>
        <div v-if="s.booking">{{ t('shiftPreview.booking', {n: s.booking.count}) }} · {{ name(s.booking.old) }} → {{ name(s.booking.new) }}</div>
        <span v-for="a in alerts(s)" :key="a.code" class="notice" :class="a.state">{{ label(a.state) }} · {{ label(a.code) }}</span>
      </div>
      <details v-if="d.people.length">
        <summary>{{ label('people') }} ({{ d.people.length }})</summary>
        <div v-for="p in d.people" :key="p.id">
          {{ p.name }} · {{ name(p.team) }} · {{ label(p.reason) }} · {{ dutyLabel(p.before) }} → {{ dutyLabel(p.after) }}
          <details v-if="auth.whyOk(p.team)" @toggle="p.open = $event.target.open">
            <summary>{{ t('why.button') }} · {{ label('current') }}</summary>
            <WhyPanel v-if="p.open" type="worker" :id="p.id" :day="d.day" :hide="['attendance','personal_cycle','team_override']" />
          </details>
        </div>
      </details>
    </article>
  </section>
</template>

<style scoped>
.impact { max-height: 60vh; overflow: auto; overflow-wrap: anywhere; line-height: 1.55; }
article { margin: 0 0 18px; }
h3 { position: sticky; top: 0; background: var(--el-fill-color-light); padding: 6px 10px; margin: 0 0 6px; }
.slot, .assignment, details { padding: 7px 10px; border-bottom: 1px solid var(--el-border-color-lighter); }
header { display: flex; justify-content: space-between; color: var(--el-text-color-primary); }
.times { font-variant-numeric: tabular-nums; }
.notice { display: inline-block; margin: 3px 5px 0 0; padding: 1px 7px; border-radius: 4px; background: var(--el-fill-color); }
.added { background: var(--preview-warn-bg); color: var(--preview-warn-text); }
.resolved { background: var(--preview-ok-bg); color: var(--preview-ok-text); }
summary { cursor: pointer; color: var(--el-color-primary); }
</style>
