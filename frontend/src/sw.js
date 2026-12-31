/* Service Worker：离线也能打开页面，并显示最后一次联网时的数据。
 * - 页面和静态文件：预缓存，断网直接打开
 * - 数据接口 GET /api/*：优先联网（5 秒超时），最近失败时直接用缓存并在后台联网，缓存响应加上 X-From-Cache 头让页面提示「离线数据」
 * - 图片 /api/files/*：按文件路径缓存（忽略每次都会变的签名参数），图片本身不会变
 * - 所有写操作（POST/PUT/PATCH/DELETE）一律不缓存；离线新建由页面的发件箱（IndexedDB）负责
 */
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from 'workbox-precaching'
import { NavigationRoute, registerRoute } from 'workbox-routing'
import { CacheFirst, Strategy } from 'workbox-strategies'
import { ExpirationPlugin } from 'workbox-expiration'
import { CacheableResponsePlugin } from 'workbox-cacheable-response'

cleanupOutdatedCaches()
// manifest.webmanifest 不进缓存：应用名称由后端按「系统名称」现给（main.py），缓存了浏览器就一直看到构建时的默认名
precacheAndRoute(self.__WB_MANIFEST.filter((e) => !String(e.url || e).endsWith('manifest.webmanifest')))

// 单页应用：所有页面地址都返回 index.html（接口地址除外）
registerRoute(new NavigationRoute(createHandlerBoundToURL('/index.html'), { denylist: [/^\/api\//, /^\/topology-app\//, /^\/camera-app\//, /^\/wincc-app\//] }))

// 不缓存的接口：登录、导出、模板下载、HTML 分析报告
// 登录页的班组 / 人员名单不用缓存：离线也登录不了，旧名单只会让人以为「还没有班组」
// 资料预览由浏览器处理 Range 和临时凭据，不能从离线缓存返回旧文件。
// 两张拓扑图：保存要对版本号，离线时拿旧数据来改会冲突，页面自己提示连不上
// WinCC 监控：旧数值不能当成现在的
// 题库和考试：答案不能留在共用手机的离线缓存里
// 意见反馈：共用手机，换人后不能看到上一个人的
const NO_CACHE = [/^\/api\/feedback(?:\/|$)/, /^\/api\/exams(?:\/|$)/, /^\/api\/(?:camera-)?topology(?:\/|$)/, /^\/api\/wincc(?:\/|$)/, /^\/api\/fault-snapshots(?:\/|$)/, /^\/api\/equipment\/docs\/\d+\/(?:preview|file)$/, /^\/api\/assistant\/imports(?:\/|$)/, /^\/api\/analysis\/\d+\/html$/, /^\/api\/auth\/login/, /^\/api\/auth\/teams/, /^\/api\/export\//, /^\/api\/equipment\/export\//, /^\/api\/equipment-stats\/xlsx/, /^\/api\/attendance\/template/, /^\/api\/glossary\/export/]

// img 请求没有登录头，只能沿用该页面最近一次带登录头的读取上下文。
const photoScopes = new Map()
async function scopedKey(request, photoScope) {
  const url = new URL(request.url)
  const auth = request.headers.get('Authorization') || ''
  const scope = photoScope || auth + '\n' + (request.headers.get('X-Department') || '')
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(scope))
  if (photoScope) url.search = ''
  url.searchParams.set('__scope', Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2, '0')).join(''))
  return url.href
}
const photoPartition = {
  cacheKeyWillBeUsed: async ({ request, params }) => scopedKey(request, await params.scope),
}
const apiPartition = { cacheKeyWillBeUsed: ({ request }) => scopedKey(request) }

const markFromCache = {
  // 从缓存拿出来的响应加个标记头（带上缓存时间）
  cachedResponseWillBeUsed: async ({ cachedResponse }) => {
    if (!cachedResponse) return cachedResponse
    const headers = new Headers(cachedResponse.headers)
    headers.set('X-From-Cache', headers.get('X-Cached-At') || '1')
    const body = await cachedResponse.blob()
    return new Response(body, { status: cachedResponse.status, statusText: cachedResponse.statusText, headers })
  },
  cacheWillUpdate: async ({ response }) => {
    if (!response || response.status !== 200) return null
    const headers = new Headers(response.headers)
    headers.set('X-Cached-At', new Date().toISOString())
    const body = await response.clone().blob()
    return new Response(body, { status: 200, statusText: response.statusText, headers })
  },
}

const NETWORK_TIMEOUT_SECONDS = 5
const RECENT_FAILURE_MS = 60_000
let lastApiFailure = -Infinity

class ApiNetworkFirst extends Strategy {
  async _handle(request, handler) {
    const recent = Date.now() - lastApiFailure < RECENT_FAILURE_MS
    const cached = recent && await handler.cacheMatch(request)

    let timer
    const network = handler.fetch(request).then((response) => {
      clearTimeout(timer)
      if (response.ok) {
        const recovered = Number.isFinite(lastApiFailure)
        lastApiFailure = -Infinity
        handler.waitUntil((async () => {
          if (response.status === 200) await handler.cachePut(request, response.clone())
          if (recovered) {
            const clients = await self.clients.matchAll({ includeUncontrolled: true })
            for (const client of clients) client.postMessage({ type: 'API_ONLINE' })
          }
        })())
      }
      return response
    }, () => {
      clearTimeout(timer)
      lastApiFailure = Date.now()
    })

    handler.waitUntil(network)
    if (cached) return cached

    const timeout = new Promise((resolve) => {
      timer = setTimeout(() => {
        lastApiFailure = Date.now()
        resolve(handler.cacheMatch(request))
      }, NETWORK_TIMEOUT_SECONDS * 1000)
    })
    const response = await Promise.race([network, timeout])
    // 超时且没有缓存时，继续等同一个网络请求。
    return response || await network || await handler.cacheMatch(request)
  }
}

const apiStrategy = new ApiNetworkFirst({
  cacheName: 'api',
  plugins: [apiPartition, markFromCache, new ExpirationPlugin({ maxEntries: 300, maxAgeSeconds: 7 * 24 * 3600 })],
})

registerRoute(
  ({ url, request }) => request.method === 'GET' && url.pathname.startsWith('/api/')
    && !url.pathname.startsWith('/api/files/') && !NO_CACHE.some((r) => r.test(url.pathname)),
  ({ event, request }) => {
    if (event.clientId && request.headers.has('Authorization')) {
      // 仅记录摘要，服务工作线程重启后首次获取上下文前直接走网络。
      photoScopes.set(event.clientId, scopedKey(request).then(key => new URL(key).searchParams.get('__scope')))
      if (photoScopes.size > 100) photoScopes.delete(photoScopes.keys().next().value)
    }
    return apiStrategy.handle({ event, request })
  },
)

registerRoute(
  ({ url, request }) => request.method === 'GET' && url.pathname.startsWith('/api/files/'),
  ({ event, request }) => {
    const scope = photoScopes.get(event.clientId)
    if (!scope) return fetch(request)
    return photoStrategy.handle({ event, request, params: { scope } })
  },
)

const photoStrategy = new CacheFirst({
    cacheName: 'photos',
    plugins: [
      photoPartition,
      new CacheableResponsePlugin({ statuses: [200] }),
      new ExpirationPlugin({ maxEntries: 400, maxAgeSeconds: 30 * 24 * 3600, purgeOnQuotaError: true }),
    ],
  })

// 页面通知：有新版本时由页面决定何时刷新（避免冲掉正在填的表单）
self.addEventListener('message', (e) => {
  if (e.data?.type === 'SKIP_WAITING') self.skipWaiting()
  if (e.data?.type === 'CLEAR_DATA') {
    photoScopes.clear()
    e.waitUntil(Promise.all([caches.delete('api'), caches.delete('photos')]))
  }
})
