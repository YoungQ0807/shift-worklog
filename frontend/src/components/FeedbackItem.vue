<script setup>
// 一条意见反馈：「我的反馈」和管理页共用。管理页多显示提交人、车间、页面、设备（admin）。
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElImage, ElTag } from 'element-plus'
import { fmtFull } from '../format'
import { localName } from '../i18n'
import { useAuth } from '../stores/auth'
import TransText from './TransText.vue'

const props = defineProps({ item: { type: Object, required: true }, admin: { type: Boolean, default: false } })
const { t } = useI18n()
const auth = useAuth()
const STATUS = { new: 'warning', doing: 'primary', done: 'success', declined: 'info' }
const dept = computed(() => (auth.multiDept ? localName(auth.deptById(props.item.department_id)) : ''))
</script>

<template>
  <article class="fb-item">
    <div class="fb-head">
      <el-tag size="small" :type="item.kind === 'problem' ? 'danger' : 'primary'" effect="plain">{{ t(`fb.kind.${item.kind}`) }}</el-tag>
      <el-tag size="small" :type="STATUS[item.status]">{{ t(`fb.status.${item.status}`) }}</el-tag>
      <span v-if="admin" class="fb-who">{{ $pn(item.author) }}<template v-if="dept"> · {{ dept }}</template></span>
      <span class="fb-muted">{{ fmtFull(item.created_at) }}</span>
      <span class="fb-act"><slot name="action" /></span>
    </div>
    <TransText :tri="item.content" :src-lang="item.content_lang" field="content" />
    <div v-if="item.photos.length" class="fb-photos">
      <el-image v-press v-for="(p, i) in item.photos" :key="i" :src="p" fit="cover" lazy :preview-src-list="item.photos" :initial-index="i" preview-teleported />
    </div>
    <div v-if="admin" class="fb-muted fb-from">
      <router-link :to="item.page">{{ item.page }}</router-link> · <span :title="item.user_agent">{{ t(`fb.device.${item.device}`) }}</span>
    </div>
    <div v-if="item.reply_lang" class="fb-reply">
      <b>{{ t('fb.reply') }}</b>
      <TransText :tri="item.reply" :src-lang="item.reply_lang" field="reply" />
    </div>
    <div v-if="admin && item.handled_at" class="fb-muted fb-from">{{ t('fb.handledBy', { name: $pn(item.handled_by), time: fmtFull(item.handled_at) }) }}</div>
  </article>
</template>

<style scoped>
.fb-item { background: var(--el-bg-color); border: 1px solid var(--el-border-color-light); border-radius: 8px; padding: 12px; margin-bottom: 10px; }
.fb-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
.fb-who { font-weight: 600; font-size: 14px; }
.fb-act { margin-left: auto; }
.fb-muted { color: var(--el-text-color-secondary); font-size: 13px; }
.fb-from { margin-top: 8px; word-break: break-all; }
.fb-from a { color: var(--el-color-primary); }
.fb-photos { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.fb-photos .el-image { width: 76px; height: 76px; border-radius: 6px; background: var(--el-fill-color); }
.fb-reply { margin-top: 10px; padding: 8px 10px; background: var(--row-hint); border-left: 3px solid var(--el-color-primary); border-radius: 4px; }
.fb-reply b { font-size: 13px; color: var(--el-text-color-regular); }
</style>
