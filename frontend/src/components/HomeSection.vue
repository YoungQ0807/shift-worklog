<script setup>
import { computed, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useAuth } from '../stores/auth'

const props = defineProps({
  section: { type: String, required: true },
  title: { type: String, required: true },
  count: { type: Number, default: null },
  defaultOpen: { type: Boolean, default: true },
  legacyKey: { type: String, default: '' },
})
const { t } = useI18n()
const auth = useAuth()
const bodyId = `home-section-${useId()}`
const identity = computed(() => `${auth.user?.id ?? 'anonymous'}:${auth.dept ?? 'none'}`)
const storageKey = computed(() => `home-section:v1:${identity.value}:${props.section}`)
const expanded = ref(props.defaultOpen)
function read() {
  try {
    const stored = localStorage.getItem(storageKey.value)
    if (stored === '1' || stored === '0') return stored === '1'
    if (props.legacyKey && auth.user?.id != null) {
      const old = localStorage.getItem(props.legacyKey)
      const ownerKey = `home-section:legacy-owner:${props.legacyKey}`
      const owner = localStorage.getItem(ownerKey)
      if ((old === '1' || old === '0') && (!owner || owner === identity.value)) {
        localStorage.setItem(ownerKey, identity.value)
        localStorage.setItem(storageKey.value, old)
        return old === '1'
      }
    }
  } catch { /* Restricted storage must not prevent using the home page. */ }
  return props.defaultOpen
}
watch(storageKey, () => { expanded.value = read() }, { immediate: true })
function toggle() {
  expanded.value = !expanded.value
  try { localStorage.setItem(storageKey.value, expanded.value ? '1' : '0') } catch { /* Session-only preference. */ }
}
</script>

<template>
  <section :class="['home-section', { 'home-section-collapsed': !expanded }]" :data-section="section">
    <div class="home-section-header">
      <button type="button" class="home-section-toggle" :aria-expanded="expanded" :aria-controls="bodyId"
              :aria-label="t(expanded ? 'common.collapseSection' : 'common.expandSection', { title })" @click="toggle">
        <span class="home-section-arrow" aria-hidden="true">{{ expanded ? '▾' : '▸' }}</span>
        <span class="home-section-title">{{ title }}</span>
        <span v-if="count !== null" class="home-section-count">{{ count }}</span>
      </button>
      <div v-if="$slots.actions" class="home-section-actions"><slot name="actions" /></div>
    </div>
    <!-- Keep rows, selection and dialogs mounted while folded. -->
    <div v-show="expanded" :id="bodyId" class="home-section-body"><slot /></div>
  </section>
</template>

<style scoped>
.home-section { min-width: 0; background: var(--el-bg-color); border: 1px solid var(--el-border-color-lighter); border-radius: 6px; margin: 12px 0; }
.home-section-header { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 12px; }
.home-section-toggle { display: flex; align-items: center; gap: 8px; flex: 1; min-width: 0; min-height: 44px; padding: 8px 0;
  border: 0; background: transparent; color: inherit; font: inherit; font-weight: 600; text-align: left; cursor: pointer; }
.home-section-toggle:focus-visible { outline: 2px solid var(--el-color-primary); outline-offset: 2px; border-radius: 3px; }
.home-section-arrow { flex: none; width: 12px; color: var(--el-text-color-regular); }
.home-section-title { line-height: 1.5; overflow-wrap: anywhere; }
.home-section-count { flex: none; border-radius: 10px; padding: 0 7px; font-size: 12px; line-height: 20px; color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.home-section-actions { flex: none; display: flex; align-items: center; gap: 6px; }
.home-section-body { padding: 0 12px 12px; }
@media (max-width: 480px) { .home-section-header { gap: 4px; padding: 0 10px; } .home-section-body { padding: 0 10px 10px; } }
</style>
