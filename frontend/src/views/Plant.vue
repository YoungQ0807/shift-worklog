<script setup>
// 一个厂下面的车间。能进的点一下进首页；还没有车间的厂显示空白提示。
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ElButton, ElEmpty } from 'element-plus'
import { localName } from '../i18n'
import { enterDept } from '../plants'
import { useAuth } from '../stores/auth'

const { t } = useI18n()
const auth = useAuth()
const route = useRoute()
const router = useRouter()

const depts = computed(() => auth.departments.filter((d) => d.is_active && d.plant === route.params.plant))
const mayEnter = (d) => auth.canSwitchDept || d.id === auth.user?.department_id
</script>

<template>
  <div class="plant-page">
    <h2>{{ t('plant.' + route.params.plant) }}</h2>
    <el-empty v-if="!depts.length" :description="t('plant.empty')" />
    <template v-else>
      <div class="list">
        <el-button v-for="d in depts" :key="d.id" size="large" :disabled="!mayEnter(d)" @click="enterDept(auth, router, d.id)">{{ localName(d) }}</el-button>
      </div>
      <p v-if="depts.some((d) => !mayEnter(d))" class="hint">{{ t('plant.noAccess') }}</p>
    </template>
  </div>
</template>

<style scoped>
.plant-page { max-width: 1100px; margin: 0 auto; padding: 16px; }
.plant-page h2 { margin: 0 0 12px; font-size: 20px; color: #3d1f63; }
.list { display: flex; flex-wrap: wrap; gap: 12px; }
.list .el-button { margin: 0; }
.hint { color: #909399; font-size: 13px; }
</style>
