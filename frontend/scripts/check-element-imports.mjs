import { readdirSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
let compilerPath
try {
  compilerPath = require.resolve('@vue/compiler-sfc')
} catch (error) {
  if (error.code !== 'MODULE_NOT_FOUND') throw error
  compilerPath = require.resolve('vue/compiler-sfc')
}
const { babelParse, compileScript, parse, walk } = require(compilerPath)

const frontend = fileURLToPath(new URL('../', import.meta.url))
const src = join(frontend, 'src')
const mainFile = join(src, 'main.js')
const appFile = join(src, 'App.vue')

function* vueFiles(directory) {
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name)
    if (entry.isDirectory()) yield* vueFiles(path)
    if (entry.isFile() && entry.name.endsWith('.vue')) yield path
  }
}

function readVue(path) {
  const { descriptor, errors } = parse(readFileSync(path, 'utf8'), { filename: path })
  if (errors.length) throw new Error(`${relative(frontend, path)}: ${errors.join('\n')}`)
  return descriptor
}

function nameVariants(tag) {
  const camel = tag.replace(/-(\w)/g, (_, letter) => letter.toUpperCase())
  return [tag, camel, camel[0].toUpperCase() + camel.slice(1)]
}

function propertyName(node, computed) {
  if (node?.type === 'StringLiteral') return node.value
  if (!computed && node?.type === 'Identifier') return node.name
}

function componentRegistrations(script) {
  const names = new Set()
  const declarations = new Map()
  for (const statement of script?.scriptAst ?? []) {
    if (statement.type !== 'VariableDeclaration') continue
    for (const { id, init } of statement.declarations) {
      if (id.type === 'Identifier') declarations.set(id.name, init)
    }
  }

  function objectProperties(expression) {
    if (expression?.type === 'Identifier') expression = declarations.get(expression.name)
    return expression?.type === 'ObjectExpression' ? expression.properties : []
  }

  function addOptions(options) {
    const registry = objectProperties(options).find(property =>
      propertyName(property.key, property.computed) === 'components')
    for (const property of objectProperties(registry?.value)) {
      const name = propertyName(property.key, property.computed)
      if (name) names.add(name)
    }
  }

  for (const statement of script?.scriptAst ?? []) {
    if (statement.type !== 'ExportDefaultDeclaration') continue
    const options = statement.declaration
    addOptions(options.type === 'CallExpression' ? options.arguments[0] : options)
  }
  for (const statement of script?.scriptSetupAst ?? []) {
    const call = statement.expression
    if (call?.type === 'CallExpression' && call.callee.name === 'defineOptions') {
      addOptions(call.arguments[0])
    }
  }
  return names
}

function isApp(node) {
  if (node?.type === 'Identifier') return node.name === 'app'
  if (node?.type !== 'CallExpression') return false
  const { callee } = node
  return callee.name === 'createApp' ||
    (callee.type === 'MemberExpression' && isApp(callee.object))
}

const globalComponents = new Set()
let hasLoading = false

function readGlobalRegistrations(statements, isMain = false) {
  const elementImports = new Map()
  for (const statement of statements) {
    if (statement.type !== 'ImportDeclaration' || statement.source.value !== 'element-plus') continue
    for (const specifier of statement.specifiers) {
      const imported = propertyName(specifier.imported, false)
      if (imported) elementImports.set(specifier.local.name, imported)
    }
  }

  for (const statement of statements) {
    walk(statement, {
      enter(node) {
        if (node.type !== 'CallExpression' || node.callee.type !== 'MemberExpression') return
        const { object, property, computed } = node.callee
        if (!isApp(object)) return
        const method = propertyName(property, computed)
        const [argument] = node.arguments
        const name = propertyName(argument, true)
        if (method === 'component' && name && node.arguments.length >= 2) {
          globalComponents.add(name)
        }
        if (method === 'directive' && name === 'loading' && node.arguments.length >= 2 && isMain) {
          hasLoading = true
        }
        if (method === 'use' && argument?.type === 'Identifier') {
          const imported = elementImports.get(argument.name)
          if (imported === 'ElLoading' && isMain) hasLoading = true
          if (imported?.startsWith('El')) globalComponents.add(imported)
        }
      },
    })
  }
}

function readScript(descriptor) {
  if (descriptor.script || descriptor.scriptSetup) {
    return compileScript(descriptor, { id: descriptor.filename })
  }
}

readGlobalRegistrations(babelParse(readFileSync(mainFile, 'utf8'), { sourceType: 'module' }).program.body, true)
const appScript = readScript(readVue(appFile))
readGlobalRegistrations([...(appScript?.scriptAst ?? []), ...(appScript?.scriptSetupAst ?? [])])

let filesChecked = 0
let componentUsages = 0
const problems = []

for (const path of vueFiles(src)) {
  filesChecked++
  const descriptor = readVue(path)
  const script = readScript(descriptor)
  const localComponents = componentRegistrations(script)
  const bindings = descriptor.scriptSetup ? script?.bindings : undefined
  const template = descriptor.template?.ast
  if (!template) continue

  const file = relative(frontend, path)
  function report(line, name) {
    problems.push(`${file}:${line} missing ${name}`)
  }

  function visit(node) {
    if (node.type === 1) {
      if (node.tag.startsWith('el-') || node.tag.startsWith('El')) {
        componentUsages++
        const variants = nameVariants(node.tag)
        if (!variants.some(name => globalComponents.has(name) || localComponents.has(name) ||
          (bindings && Object.hasOwn(bindings, name)))) {
          report(node.loc.start.line, variants.at(-1))
        }
      }
      for (const prop of node.props) {
        if (prop.type === 7 && prop.name === 'loading' && !hasLoading) {
          report(prop.loc.start.line, 'v-loading')
        }
      }
    }
    for (const child of node.children ?? []) visit(child)
  }
  visit(template)
}

if (problems.length) {
  console.error(problems.join('\n'))
  process.exitCode = 1
} else {
  console.log(`Checked ${filesChecked} Vue files and ${componentUsages} Element Plus component usages.`)
}
