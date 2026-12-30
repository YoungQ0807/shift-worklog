<script setup>
// DXF / DWG 阅读：拖动、滚轮 / 双指缩放、图层开关、切换布局。只看不改，解析全在浏览器里（src/cad.js）。
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps({ src: { type: String, required: true }, name: { type: String, required: true },
  ask: { type: Function, default: null } }) // ask：要看译文时向服务器要译文（docTranslate.js）
const emit = defineEmits(['translated', 'ready', 'failed'])
const { t } = useI18n()
const MAX_MB = 60 // 再大浏览器内存吃不消，手机更早
const area = ref(null)
const cad = shallowRef(null)
const status = ref('loading') // loading / parsing / ready / failed / network / tooLarge
const percent = ref(0)
const megabytes = ref(0)
const layers = ref([])
const layouts = ref([])
const layout = ref('')
const showLayers = ref(false)
const textBusy = ref(true)
const abort = new AbortController()
let closed = false

const message = computed(() => t('cad.' + status.value, { n: status.value === 'loading' ? percent.value : megabytes.value, max: MAX_MB }))

async function fetchFile() {
  const response = await fetch(props.src, { signal: abort.signal, credentials: 'same-origin' })
  if (!response.ok) throw new Error('HTTP ' + response.status)
  const total = Number(response.headers.get('Content-Length')) || 0
  megabytes.value = Math.ceil(total / 1048576)
  if (total > MAX_MB * 1048576) {
    abort.abort()
    return null
  }
  const parts = []
  let size = 0
  const reader = response.body.getReader()
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    parts.push(value)
    size += value.length
    if (total) percent.value = Math.floor(100 * size / total)
  }
  return new Blob(parts).arrayBuffer()
}

onMounted(async () => {
  let content
  try {
    content = await fetchFile()
  } catch {
    if (!closed) { status.value = 'network'; emit('failed') }
    return
  }
  if (closed) return
  if (!content) { status.value = 'tooLarge'; emit('failed'); return }
  status.value = 'parsing'
  try {
    const { openCad } = await import('../cad')
    const opened = await openCad(area.value, props.name, content, () => !closed, props.ask)
    if (closed) { opened?.close(); return }
    cad.value = opened
    if (opened.translated) emit('translated', opened.translated)
    refresh()
    status.value = 'ready'
    emit('ready', opened.texts)
    opened.textReady.then(() => { textBusy.value = false })
  } catch (error) {
    if (closed) return
    console.warn('CAD preview failed', error)
    status.value = 'failed'
    emit('failed')
  }
})
onBeforeUnmount(() => {
  closed = true
  abort.abort()
  cad.value?.close()
})

// 找词、跳到第几处（DocumentPreview 调用）
let hits = []
defineExpose({
  find: terms => { hits = cad.value && terms.length ? cad.value.find(terms) : []; cad.value?.unmark(); return hits.length },
  async locate(i) {
    await cad.value?.locate(hits[i])
    if (!closed) layout.value = cad.value.layout()
  },
})

function refresh() {
  layers.value = cad.value.layers()
  layouts.value = cad.value.layouts()
  layout.value = cad.value.layout()
}
function toggle(layer) {
  cad.value.setLayer(layer.name, !layer.on)
  layers.value = cad.value.layers()
}
function allOn() {
  for (const layer of layers.value) if (!layer.on) cad.value.setLayer(layer.name, true)
  layers.value = cad.value.layers()
}
function switchLayout(id) {
  cad.value.unmark()
  cad.value.setLayout(id)
  layout.value = id
}
</script>

<template>
  <div class="cad-reader">
    <div class="cad-controls">
      <button type="button" :aria-label="t('pdf.out')" :disabled="!cad" @click="cad.zoom(1 / 1.5)">−</button>
      <button type="button" :disabled="!cad" @click="cad.fit()">{{ t('cad.fit') }}</button>
      <button type="button" :aria-label="t('pdf.in')" :disabled="!cad" @click="cad.zoom(1.5)">+</button>
      <button type="button" :disabled="!cad" :aria-expanded="showLayers" @click="showLayers = !showLayers">{{ t('cad.layers') }}</button>
      <select :aria-label="t('cad.layout')" :disabled="layouts.length < 2" :value="layout" @change="switchLayout($event.target.value)">
        <option v-if="!layouts.length" value="">{{ t('cad.layout') }}</option>
        <option v-for="item in layouts" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
    </div>
    <div class="cad-stage">
      <div ref="area" class="cad-canvas"></div>
      <div v-if="status !== 'ready'" class="cad-message" role="status">{{ message }}</div>
      <div v-if="showLayers" class="cad-layers">
        <button type="button" @click="allOn">{{ t('cad.allOn') }}</button>
        <label v-for="layer in layers" :key="layer.name">
          <input type="checkbox" :checked="layer.on" @change="toggle(layer)">
          <i :style="{ background: layer.color }"></i><span>{{ layer.name }}</span>
        </label>
      </div>
    </div>
    <div class="cad-note">{{ t(status === 'ready' && textBusy ? 'cad.text' : 'cad.note') }}</div>
  </div>
</template>

<style scoped>
.cad-reader { width:100%; height:100%; min-width:0; display:flex; flex-direction:column; }
.cad-controls { display:flex; align-items:center; justify-content:center; flex-wrap:wrap; gap:4px; padding:4px 0; }
.cad-controls button, .cad-controls select { border:1px solid var(--el-border-color); border-radius:6px; background:var(--el-bg-color); color:inherit; min-width:36px; height:40px; padding:0 10px; font-size:14px; }
.cad-controls select { width:100px; }
.cad-controls :disabled { opacity:.4; }
.cad-stage { position:relative; flex:1; min-height:0; overflow:hidden; background:#000; } /* theme-ok：图纸保持原色 */
.cad-canvas { position:absolute; inset:0; touch-action:none; }
.cad-canvas :deep(.cad-mark) { position:absolute; left:0; top:0; z-index:3; box-sizing:border-box; border:2px solid #ffd21f; border-radius:3px; background:rgba(255,210,31,.22); pointer-events:none; } /* theme-ok：图纸保持原色 */
.cad-message { position:absolute; inset:0; z-index:5; display:grid; place-items:center; padding:24px; text-align:center; background:var(--el-fill-color-light); color:var(--el-text-color-regular); }
.cad-layers { position:absolute; top:8px; right:8px; z-index:4; width:min(260px, 80%); max-height:calc(100% - 16px); overflow:auto; padding:8px; border-radius:6px; background:var(--el-bg-color); box-shadow:var(--el-box-shadow-light); }
.cad-layers button { border:0; background:none; color:var(--el-color-primary); padding:6px 0; cursor:pointer; }
.cad-layers label { display:flex; align-items:center; gap:8px; min-height:34px; }
.cad-layers i { flex:none; width:12px; height:12px; border:1px solid var(--el-border-color); }
.cad-layers span { overflow-wrap:anywhere; }
.cad-note { font-size:12px; color:var(--el-text-color-secondary); padding:4px 8px; text-align:center; min-height:42px; display:grid; place-items:center; }
@media (min-width:700px) { .cad-note { min-height:26px; } }
</style>
