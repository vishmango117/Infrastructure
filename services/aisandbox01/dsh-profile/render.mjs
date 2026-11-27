#!/usr/bin/env node
/**
 * Container entrypoint for the DSH orchestrator.
 *
 * 1. seeds the profile's node_modules with the dispatch plugin and its @deepseek-ai symlinks,
 * 2. renders the deployment overlay into /run/dsh/sandbox.patch.yml,
 * 3. binds the container's primary IPv4 (the pinned release rejects wildcard binds) and starts DSH.
 *
 * It forwards SIGTERM/SIGINT and exits with DSH's status.
 */
import { spawn } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { networkInterfaces, tmpdir } from 'node:os'
import { dirname, join } from 'node:path'

process.umask(0o077)

const env = (name, fallback) => {
  const value = process.env[name]
  return value === undefined || value === '' ? fallback : value
}
const fail = (message) => {
  console.error(`dsh-entrypoint: ${message}`)
  process.exit(1)
}

const home = env('DSH_HOME', '/home/dsh/.dsh')
const profileModules = join(home, 'profiles', 'web', 'node_modules')
const globalModules = '/usr/local/lib/node_modules/@deepseek-ai/dsh/node_modules/@deepseek-ai'
const PLUGIN = '@dsh-local/sandbox-dispatch'

const safe = (label, value) => {
  if (/['\n\r]/.test(value)) fail(`${label} must not contain quotes or newlines: ${JSON.stringify(value)}`)
  return value
}

// 1. profile-local plugin + links to the pinned DSH packages
const pluginDir = join(profileModules, '@dsh-local', 'sandbox-dispatch')
mkdirSync(dirname(pluginDir), { recursive: true })
mkdirSync(join(profileModules, '@deepseek-ai'), { recursive: true })
// Always refresh from the image: an upgraded container must not keep a stale plugin in the volume.
rmSync(pluginDir, { recursive: true, force: true })
cpSync('/opt/dsh-plugin', pluginDir, { recursive: true })
for (const pkg of ['dsh-tools', 'dsh-llm']) {
  const link = join(profileModules, '@deepseek-ai', pkg)
  if (!existsSync(link)) symlinkSync(join(globalModules, pkg), link)
}

// 2. overlay
const port = env('DSH_PORT', '3080')
if (!/^\d+$/.test(port) || Number(port) < 1 || Number(port) > 65535) fail(`DSH_PORT is not a valid port: ${port}`)
const inferenceHost = safe('INFERENCE_HOST', env('INFERENCE_HOST', 'host.containers.internal'))
const models = env('LMSTUDIO_MODELS', '')
  .split(',')
  .map((model) => model.trim())
  .filter(Boolean)
  .map((model) => safe('LMSTUDIO_MODELS', model))
const modelBlock = models.length
  ? models.map((model) => `          - id: '${model}'`).join('\n')
  : '          []'
const strataModels = env('STRATA_MODELS', 'deepseek-v4.1-flash-ista-das-coder')
  .split(',')
  .map((model) => model.trim())
  .filter(Boolean)
  .map((model) => safe('STRATA_MODELS', model))
const strataModelBlock = strataModels.length
  ? strataModels.map((model) => `          - id: '${model}'`).join('\n')
  : '          []'
const overlay = readFileSync(new URL('./sandbox.patch.yml.tmpl', import.meta.url), 'utf8')
  .replaceAll('__INFERENCE_BASE_URL__', safe('INFERENCE_HOST', `http://${inferenceHost}:1234/v1`))
  .replaceAll('__LMSTUDIO_MODELS__', modelBlock)
  .replaceAll('__STRATA_BASE_URL__', safe('STRATA_BASE_URL', env('STRATA_BASE_URL', 'http://host.docker.internal:47832/v1')))
  .replaceAll('__STRATA_MODELS__', strataModelBlock)

const overlayDir = '/run/dsh'
let overlayPath
try {
  mkdirSync(overlayDir, { recursive: true })
  overlayPath = join(overlayDir, 'sandbox.patch.yml')
} catch {
  overlayPath = join(tmpdir(), 'sandbox.patch.yml')
}
writeFileSync(overlayPath, overlay, { mode: 0o600 })

// 3. bind address: the pinned release takes one concrete local address, never a wildcard
function primaryAddress() {
  if (process.env.DSH_HOST_ADDRESS) return process.env.DSH_HOST_ADDRESS
  let iface
  try {
    const routes = readFileSync('/proc/net/route', 'utf8').trim().split('\n').slice(1)
    for (const line of routes) {
      const fields = line.trim().split(/\s+/)
      if (fields[1] === '00000000' && (parseInt(fields[3], 16) & 0x2) === 0x2) {
        iface = fields[0]
        break
      }
    }
  } catch {
    /* fall through to any non-loopback IPv4 */
  }
  const interfaces = networkInterfaces()
  const candidates = (iface && interfaces[iface]) || Object.values(interfaces).flat()
  const address = (candidates ?? []).find((entry) => entry.family === 'IPv4' && !entry.internal)
  if (!address) fail('no non-loopback IPv4 address found; set DSH_HOST_ADDRESS')
  return address.address
}

const host = primaryAddress()
const trusted = [`localhost:${port}`, `127.0.0.1:${port}`]
for (const entry of env('DSH_TRUSTED_HOSTS', '').split(',')) {
  const value = entry.trim()
  if (value) trusted.push(value)
}
const args = ['web', '--patch', overlayPath, '--host', host, '--port', port, '--no-open']
const tlsCert = env('DSH_TLS_CERT', '')
const tlsKey = env('DSH_TLS_KEY', '')
if (tlsCert || tlsKey) {
  if (!existsSync(tlsCert) || !existsSync(tlsKey)) fail('DSH_TLS_CERT and DSH_TLS_KEY must both exist')
  args.push('--tls-cert', tlsCert, '--tls-key', tlsKey)
}
const publicUrl = env('DSH_PUBLIC_URL', '').trim()
if (publicUrl) {
  if (!/^https?:\/\/[^/\s]+\/?$/.test(publicUrl)) fail(`DSH_PUBLIC_URL must be an http(s) root: ${publicUrl}`)
  args.push('--public-url', publicUrl)
}
for (const authority of [...new Set(trusted)]) args.push('--trusted-host', authority)

console.log(`dsh-entrypoint: binding ${host}${tlsCert ? ' (tls)' : ''}:${port}; trusted ${[...new Set(trusted)].join(', ')}${publicUrl ? `; advertised ${publicUrl}` : ''}`)

// The bootstrap gate needs the per-process launch token; capture it from DSH's own output.
const tokenPath = join(overlayDir, 'launch-token')
let tokenWritten = false
function scan(text) {
  if (tokenWritten) return
  const match = /[?&]token=([A-Za-z0-9_-]{16,})/.exec(text)
  if (!match) return
  try {
    writeFileSync(tokenPath, match[1], { mode: 0o600 })
    tokenWritten = true
  } catch (error) {
    console.error(`dsh-entrypoint: could not write ${tokenPath}: ${error.message}`)
  }
}

const child = spawn('dsh', args, { stdio: ['inherit', 'pipe', 'pipe'], env: process.env })
for (const [stream, sink] of [[child.stdout, process.stdout], [child.stderr, process.stderr]]) {
  stream.setEncoding('utf8')
  let pending = ''
  stream.on('data', (chunk) => {
    sink.write(chunk)
    pending += chunk
    const lines = pending.split('\n')
    pending = lines.pop() ?? ''
    for (const line of lines) scan(line)
    if (pending.length > 4096) pending = pending.slice(-4096)
  })
}
for (const signal of ['SIGTERM', 'SIGINT']) {
  process.on(signal, () => child.kill(signal))
}
child.on('exit', (code, signal) => process.exit(code ?? (signal ? 1 : 0)))
child.on('error', (error) => fail(`could not start dsh: ${error.message}`))
