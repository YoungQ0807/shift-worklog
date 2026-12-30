import { readdirSync, readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    vue(),
    {
      name: 'pdf-local-assets',
      apply: 'build',
      generateBundle() {
        const root = 'node_modules/pdfjs-dist'
        const copy = (src, dest = src) => this.emitFile({
          type: 'asset', fileName: 'pdfjs/' + dest, source: readFileSync(root + '/' + src),
        })
        copy('LICENSE')
        copy('legacy/build/pdf.worker.min.mjs', 'worker.js')
        for (const dir of ['cmaps', 'standard_fonts', 'wasm']) {
          for (const name of readdirSync(root + '/' + dir)) copy(dir + '/' + name)
        }
      },
    },
    {
      // CAD 阅读（src/cad.js）的两个 Worker 和 LibreDWG；字体在 public/cad/fonts。
      // 组件里写死了外网字体地址，刚启动时会先去那里取：构建时换成本机的，内网不连外网（找不到就报错，免得升级组件后又漏出去）
      name: 'cad-local-assets',
      apply: 'build',
      generateBundle(_, bundle) {
        const CDN = /https:\/\/cdn\.jsdelivr\.net\/gh\/mlightcad\/cad-data\/fonts\//g
        const REPO = /https:\/\/cdn\.jsdelivr\.net\/gh\/mlightcad\/cad-data@main\/?/g
        const local = (code) => code.replace(CDN, '/cad/fonts/').replace(REPO, '/cad/')
        const root = 'node_modules/@mlightcad/'
        const text = readFileSync(root + 'cad-simple-viewer/dist/mtext-renderer-worker.js', 'utf8')
        const chunks = Object.values(bundle).filter((c) => c.type === 'chunk' && c.code.includes('cdn.jsdelivr.net'))
        if (local(text) === text || !chunks.length) this.error('CAD 组件里的外网字体地址变了，请核对 vite.config.js')
        for (const c of chunks) c.code = local(c.code)
        if ([local(text), ...chunks.map((c) => c.code)].some((c) => c.includes('cdn.jsdelivr.net'))) {
          this.error('CAD 组件里还有外网地址')
        }
        this.emitFile({ type: 'asset', fileName: 'cad/mtext-renderer-worker.js', source: local(text) })
        for (const name of ['libredwg-parser-worker.js', 'libredwg-web.wasm']) {
          this.emitFile({ type: 'asset', fileName: 'cad/' + name, source: readFileSync(root + 'libredwg-converter/dist/' + name) })
        }
      },
    },
    VitePWA({
      strategies: 'injectManifest',
      srcDir: 'src',
      filename: 'sw.js',
      registerType: 'prompt',
      injectRegister: false, // 在 main.js 里自己注册，以便提示「有新版本」
      injectManifest: { globPatterns: ['**/*.{js,css,html,png,svg,woff2}'], globIgnores: ['pdfjs/**', 'cad/**', 'assets/cad*', 'topology-app/**', 'camera-app/**', 'wincc-app/theme-frame.js'], // 拓扑图程序较大，打开那一页时才下载
        maximumFileSizeToCacheInBytes: 4 * 1024 * 1024 },
      includeAssets: ['favicon.png', 'icons/apple-touch-icon.png'],
      manifest: {
        name: '工作记录 · Radni dnevnik',
        short_name: '工作记录',
        description: '交接班与工作记录 / Primopredaja smene i radni dnevnik',
        lang: 'zh',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        orientation: 'portrait',
        background_color: '#f4f5f7',
        theme_color: '#1f2d3d',
        icons: [
          { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icons/maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      devOptions: { enabled: false },
    }),
  ],
  server: {
    host: true,
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  // 构建产物直接放到后端 static/，由 FastAPI 统一提供
  build: { outDir: '../backend/static', emptyOutDir: true },
})
