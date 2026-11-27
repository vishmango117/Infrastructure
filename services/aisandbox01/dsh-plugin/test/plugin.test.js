/** Unit tests for the dispatch plugin: binding, schemas, error mapping, cancellation, session header. */
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { after, test } from 'node:test'

import { apply, resolveArgv } from '../index.js'
import { SandboxError } from '../manager.js'

import { startStub } from './stub-manager.js'

const TOKEN = 'test-token'
const dir = mkdtempSync(join(tmpdir(), 'dsh-plugin-test-'))
const tokenFile = join(dir, 'client-token')
writeFileSync(tokenFile, `${TOKEN}\n`)

const stubs = []
async function stub(options) {
  const server = await startStub(options)
  stubs.push(server)
  return server
}
after(() => Promise.all(stubs.map((server) => server.close())))

function mount(baseUrl, overrides = {}) {
  const tools = new Map()
  const ctx = { tools: { register: (tool) => tools.set(tool.name, tool) } }
  apply(ctx, { sandboxId: 'SB2', managerUrl: baseUrl, tokenFile, ...overrides })
  return tools
}

const exec = (sessionId = 's-1', signal = undefined) => ({ signal, agent: { sessionId } })

test('rejects an invalid sandbox binding', () => {
  for (const sandboxId of ['SB6', 'sb2', undefined, 3]) {
    assert.throws(() => mount('http://127.0.0.1:1', { sandboxId }), /sandboxId must be one of SB1, SB2, SB3, SB4, SB5/)
  }
})

test('rejects an invalid manager URL or missing token', () => {
  assert.throws(() => mount('manager:8600'), /managerUrl must be an http\(s\) base URL/)
  assert.throws(() => mount('http://127.0.0.1:1', { tokenFile: join(dir, 'missing') }), /ENOENT/)
})

test('registers four tools and no schema can choose the execution sandbox', async () => {
  const server = await stub()
  const tools = mount(server.baseUrl)
  assert.deepEqual([...tools.keys()].sort(),
    ['sandbox_read_file', 'sandbox_request_transfer', 'sandbox_run', 'sandbox_status'])
  const properties = (name) => tools.get(name).parameters.properties ?? {}
  assert.deepEqual(Object.keys(properties('sandbox_status')), [])
  for (const name of ['sandbox_run', 'sandbox_read_file']) {
    const keys = Object.keys(properties(name))
    assert.ok(keys.length > 0, `${name} declares no parameters`)
    assert.ok(!keys.some((key) => /sandbox|url|manager|host/i.test(key)), `${name}: ${keys}`)
  }
  assert.deepEqual(properties('sandbox_request_transfer').destination.enum, ['SB1', 'SB3', 'SB4', 'SB5'])
  assert.deepEqual(tools.get('sandbox_read_file').parameters.required, ['path'])
  assert.deepEqual(tools.get('sandbox_run').parameters.properties.argv.items.type, 'string')
})

test('runs a command, polls to completion and sends the session header', async () => {
  const server = await stub({
    taskViews: [
      { task_id: 't1', status: 'running' },
      { task_id: 't1', status: 'succeeded', exit_code: 0, stdout: 'from-sb2', stderr: '', stdout_truncated: false, stderr_truncated: false },
    ],
  })
  const tool = mount(server.baseUrl).get('sandbox_run')
  const value = await tool.execute({ command: 'hostname' }, exec('session-42'))
  assert.equal(value.sandbox, 'SB2')
  assert.equal(value.status, 'succeeded')
  assert.equal(value.stdout, 'from-sb2')
  const dispatch = server.state.requests.find((request) => request.method === 'POST')
  assert.deepEqual(dispatch.body.argv, ['sh', '-lc', 'hostname'])
  assert.equal(dispatch.headers['x-dsh-session'], 'session-42')
  assert.equal(dispatch.headers.authorization, `Bearer ${TOKEN}`)
  assert.equal(value.task_id, 't1')
})

test('reads the session id from the runtime Agent shape', async () => {
  const server = await stub()
  const tool = mount(server.baseUrl).get('sandbox_run')
  const shapes = [
    [{ agent: { session: { id: 'sess-runtime' } } }, 'sess-runtime'],
    [{ agent: { sessionId: 'sess-declared' } }, 'sess-declared'],
    [{ agent: { id: 'sess-agent-id' } }, 'sess-agent-id'],
    [{}, undefined],
  ]
  for (const [context, expected] of shapes) {
    server.state.requests.length = 0
    await tool.execute({ command: 'true' }, { signal: undefined, ...context })
    const dispatch = server.state.requests.find((request) => request.method === 'POST')
    assert.equal(dispatch.headers['x-dsh-session'], expected, JSON.stringify(context))
  }
})

test('command and argv are mutually exclusive', async () => {
  const server = await stub()
  const tool = mount(server.baseUrl).get('sandbox_run')
  await assert.rejects(tool.execute({ command: 'id', argv: ['id'] }, exec()), (error) => {
    assert.equal(error.code, 'INVALID_ARGS')
    assert.match(error.message, /exactly one of "command"/)
    return true
  })
  await assert.rejects(tool.execute({}, exec()), (error) => error.code === 'INVALID_ARGS')
  assert.deepEqual(resolveArgv({ argv: ['python3', '--version'] }), ['python3', '--version'])
})

test('manager errors map to SANDBOX_ codes and name the sandbox', async () => {
  const cases = [
    [503, 'sandbox_unavailable', 'SANDBOX_UNAVAILABLE'],
    [403, 'command_not_allowed', 'SANDBOX_COMMAND_NOT_ALLOWED'],
    [400, 'path_outside_workspace', 'SANDBOX_PATH_OUTSIDE_WORKSPACE'],
    [413, 'too_large', 'SANDBOX_TOO_LARGE'],
  ]
  for (const [status, code, expected] of cases) {
    const server = await stub({ fail: () => ({ status, error: { code, message: 'refused' } }) })
    const tool = mount(server.baseUrl).get('sandbox_run')
    await assert.rejects(tool.execute({ command: 'id' }, exec()), (error) => {
      assert.ok(error instanceof SandboxError)
      assert.equal(error.code, expected)
      assert.match(error.message, /^SB2: /)
      assert.match(error.message, new RegExp(code))
      return true
    })
  }
})

test('an unreachable manager reports sandbox_unavailable', async () => {
  const tool = mount('http://127.0.0.1:9').get('sandbox_run')
  await assert.rejects(tool.execute({ command: 'id' }, exec()), (error) => {
    assert.equal(error.code, 'SANDBOX_UNAVAILABLE')
    return true
  })
})

test('cancelling the tool cancels the manager task', async () => {
  const server = await stub({ taskViews: [{ task_id: 't1', status: 'running' }] })
  const tool = mount(server.baseUrl).get('sandbox_run')
  const controller = new AbortController()
  const running = tool.execute({ command: 'sleep 300' }, exec('s-abort', controller.signal))
  setTimeout(() => controller.abort(), 50)
  await assert.rejects(running, (error) => error.name === 'AbortError')
  assert.equal(server.state.cancelled.length, 1)
})

test('reads text and reports binary files by hash', async () => {
  const server = await stub({
    files: { 'notes.txt': Buffer.from('hello\n'), 'blob.bin': Buffer.from([0, 1, 2, 255]) },
  })
  const tool = mount(server.baseUrl).get('sandbox_read_file')
  const notes = await tool.execute({ path: 'notes.txt' }, exec())
  assert.equal(notes.text, 'hello\n')
  assert.equal(notes.size, 6)
  const blob = await tool.execute({ path: 'blob.bin' }, exec())
  assert.equal(blob.text, null)
  assert.equal(blob.size, 4)
  assert.equal(blob.sha256, createHash('sha256').update(Buffer.from([0, 1, 2, 255])).digest('hex'))
  await assert.rejects(tool.execute({ path: 'missing.txt' }, exec()), (error) => error.code === 'SANDBOX_NOT_FOUND')
})

test('requests a transfer that stays pending', async () => {
  const server = await stub()
  const tool = mount(server.baseUrl).get('sandbox_request_transfer')
  const value = await tool.execute({ path: 'report.md', destination: 'SB1' }, exec('s-7'))
  assert.deepEqual(value, { transfer_id: 'x1', status: 'pending', destination: 'SB1' })
  assert.deepEqual(server.state.transfers, [{ source: 'SB2', target: 'SB1', path: 'report.md' }])
})

test('status reports health and boot id', async () => {
  const server = await stub()
  const value = await mount(server.baseUrl).get('sandbox_status').execute({}, exec())
  assert.deepEqual(value, { sandbox: 'SB2', healthy: true, name: 'Research', purpose: 'web research', boot_id: 'boot-1' })
})
