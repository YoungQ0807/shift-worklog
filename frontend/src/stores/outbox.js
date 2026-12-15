import { defineStore } from 'pinia'
import api from '../api'
import { deleteEntry, getEntries, isNetworkError, putEntry, uuid } from '../offline'
import { useAuth } from './auth'

const QUICK_MS = 4000
const inFlight = new Map()
let activeSync
const currentToken = () => localStorage.getItem('token')

// 超时后 race 仍会接收后台请求的拒绝，错误由发件箱保留。
export async function waitForSync(sync, timeout = QUICK_MS) {
  let timer
  try {
    return await Promise.race([sync, new Promise((resolve) => {
      timer = setTimeout(() => resolve(null), timeout)
    })])
  } finally {
    clearTimeout(timer)
  }
}

export const useOutbox = defineStore('outbox', {
  state: () => ({ entries: [], syncing: false, online: navigator.onLine, lastSyncedTaskIds: [] }),
  getters: {
    count: (s) => s.entries.length,
    /** 某条任务还没同步的状态（最后一次点的），没有返回 null */
    // 保存后 4 秒还没发完时的提示：网络不通 → 「已存为草稿」；网络看起来正常（例如照片大、还在传）→ 「正在后台发送」
    queuedMsg: (s) => (offlineKey = 'outbox.savedOffline') => (s.online ? 'outbox.sending' : offlineKey),
    pendingStatus: (s) => (taskId) => {
      const e = s.entries.filter((x) => x.type === 'status' && x.task_id === taskId).at(-1)
      return e ? e.status : null
    },
  },
  actions: {
    async refresh() {
      const auth = useAuth()
      const userId = auth.user?.id
      const token = currentToken()
      const entries = userId == null ? [] : await getEntries(userId)
      if (auth.user?.id === userId && currentToken() === token) {
        this.entries = entries
        if (activeSync?.token !== token) this.syncing = false
      }
    },

    /** 新建任务（含图片）：先存本地再同步。返回同步后的任务；仍在发送或离线时返回 null */
    async submitTask(body, photos) {
      const auth = useAuth()
      const entry = {
        key: body.client_id, user_id: auth.user.id, type: 'task', task: body, task_id: null,
        photos, saved_at: Date.now(), error: null,
      }
      return this.saveEntry(entry)
    },

    /** 给已有任务补充图片 */
    async submitPhotos(taskId, photos) {
      const auth = useAuth()
      const entry = {
        key: uuid(), user_id: auth.user.id, type: 'photos', task: null, task_id: taskId,
        photos, saved_at: Date.now(), error: null,
      }
      return this.saveEntry(entry)
    },

    /** 开始 / 完成任务（离线也能点）：expect = 点的时候看到的状态，at = 点的时间。
     *  快速同步时返回新任务；仍在发送或离线时返回 null */
    async submitStatus(task, status, endAt, startAt) {
      const auth = useAuth()
      const expect = this.pendingStatus(task.id) || task.status
      const entry = {
        key: uuid(), user_id: auth.user.id, type: 'status', task: null, task_id: task.id,
        status, expect, end_at: endAt, start_at: startAt, at: new Date().toISOString(), label: task.content?.[task.source_lang] || task.content?.zh || '',
        photos: [], saved_at: Date.now(), error: null,
      }
      return this.saveEntry(entry)
    },

    /** 班次日志：加一条（离线也能写，按写的时间归班次）。快速同步时返回新日志；仍在发送或离线时返回 null */
    async submitLog(task, content, lang) {
      const auth = useAuth()
      const entry = {
        key: uuid(), user_id: auth.user.id, type: 'log', task: null, task_id: task.id,
        log: { client_id: null, content, lang, recorded_at: new Date().toISOString() },
        label: content, photos: [], saved_at: Date.now(), error: null,
      }
      entry.log.client_id = entry.key
      return this.saveEntry(entry)
    },

    async saveEntry(entry) {
      const running = inFlight.get(entry.key)
      if (running) return navigator.onLine === false ? null : waitForSync(running.promise)
      await putEntry(entry)
      await this.refresh()
      return waitForSync(this.syncEntry(entry))
    },

    syncEntry(entry) {
      const token = currentToken()
      if (!token || useAuth().user?.id !== entry.user_id) return Promise.resolve(null)
      if (navigator.onLine === false) {
        this.online = false
        return Promise.resolve(null)
      }
      const running = inFlight.get(entry.key)
      if (running) return running.promise

      // 完成前的日志和同一任务的状态变更要按录入顺序发送。
      const index = entry.type === 'status' ? this.entries.findIndex((e) => e.key === entry.key) : 0
      const previous = this.entries.slice(0, Math.max(0, index))
        .filter((e) => e.task_id === entry.task_id && !e.error && (e.type === 'status' || e.type === 'log'))
        .map((e) => inFlight.get(e.key)?.promise.catch(() => null))
      const sync = (async () => {
        for (const earlier of previous) {
          if (!await earlier) return null
        }
        if (navigator.onLine === false || currentToken() !== token) return null
        return this.sendEntry(entry, token)
      })().finally(() => inFlight.delete(entry.key))
      inFlight.set(entry.key, { token, promise: sync })
      return sync
    },

    /** 同步一条。成功返回任务或日志；网络失败保留在本地；服务器拒绝则记录错误并抛出 */
    async sendEntry(entry, token) {
      try {
        let task = null
        if (entry.type === 'log') {
          task = (await api.post(`/tasks/${entry.task_id}/logs`, entry.log, { silent: true })).data
        } else if (entry.type === 'status') {
          task = (await api.post(`/tasks/${entry.task_id}/status`, { status: entry.status, expect: entry.expect, at: entry.at, end_at: entry.end_at, start_at: entry.start_at }, { silent: true })).data
        } else if (entry.task_id == null) {
          task = (await api.post('/tasks', entry.task, { silent: true })).data
          entry.task_id = task.id
          await putEntry(entry)
        }
        for (const p of entry.photos) {
          if (p.done) continue
          if (currentToken() !== token) return null
          const fd = new FormData()
          fd.append('file', p.blob, p.name)
          fd.append('client_id', p.client_id)
          if (p.lastModified) fd.append('last_modified', String(p.lastModified))
          if (p.exif_datetime) fd.append('exif_datetime', p.exif_datetime)
          if (p.exif_offset) fd.append('exif_offset', p.exif_offset)
          await api.post(`/tasks/${entry.task_id}/attachments`, fd, { silent: true, timeout: 120000 })
          p.done = true
          await putEntry(entry)
        }
        await deleteEntry(entry.key)
        await this.refresh()
        this.online = true
        this.lastSyncedTaskIds = [...this.lastSyncedTaskIds, entry.task_id]
        return task || { id: entry.task_id }
      } catch (err) {
        if (isNetworkError(err)) {
          this.online = false
          entry.error = null
          await putEntry(entry)
          await this.refresh()
          return null
        }
        if (err.response?.status === 401) throw err // 登录过期：草稿保留，重新登录后再同步
        entry.error = err.response?.data?.detail || String(err.response?.status || err.message)
        await putEntry(entry)
        await this.refresh()
        throw err
      }
    },

    /** 同步全部；返回成功条数 */
    async syncAll() {
      const token = currentToken()
      if (!token) return 0
      if (activeSync?.token === token) return activeSync.promise
      if (navigator.onLine === false) {
        this.online = false
        return 0
      }
      this.syncing = true
      const promise = this.syncCurrentUser(token)
      activeSync = { token, promise }
      try {
        return await promise
      } finally {
        if (activeSync?.promise === promise) {
          activeSync = null
          this.syncing = false
        }
      }
    },

    async syncCurrentUser(token) {
      let n = 0
      await this.refresh()
      for (const key of this.entries.map((e) => e.key)) {
        if (currentToken() !== token) break
        const running = inFlight.get(key)
        if (running && running.token !== token) {
          // 同一个人重新登录时，先等上一会话的请求保存进度。
          await running.promise.catch(() => null)
          if (currentToken() !== token) break
          await this.refresh()
        }
        if (currentToken() !== token) break
        const e = this.entries.find((entry) => entry.key === key)
        if (!e) continue
        try {
          if (await this.syncEntry(e)) n++
          else break // 网络不通或已退出，后面的也不用试了
        } catch {
          /* 已记录在 entry.error */
        }
      }
      return n
    },

    async discard(key) {
      await deleteEntry(key)
      await this.refresh()
    },
  },
})
