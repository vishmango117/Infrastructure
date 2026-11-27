/**
 * `dsh-sandbox-dispatch`: the only way an operator-selected session reaches a sandbox.
 *
 * One instance is mounted per preset, configured with the sandbox it is bound to. No tool here accepts a
 * sandbox identifier (except a transfer destination, which is operator-approved) or a manager address, so
 * the model cannot move execution out of the sandbox the operator chose.
 */
import { readFileSync } from 'node:fs'

import { defineTool, ToolArgsError } from '@deepseek-ai/dsh-tools'

import { SandboxClient } from './manager.js'

export const name = 'dsh-sandbox-dispatch'
export const inject = ['tools']

export const SANDBOX_IDS = ['SB1', 'SB2', 'SB3', 'SB4', 'SB5']
const LABELS = { SB1: 'General', SB2: 'Research', SB3: 'Development', SB4: 'Claude', SB5: 'Strata' }

const text = (value) => [{ type: 'text', text: value }]
const nullable = (spec) => ({ oneOf: [spec, { type: 'null' }] })

function readToken(path) {
  if (typeof path !== 'string' || path === '') {
    throw new Error('dsh-sandbox-dispatch: tokenFile must be a path to the manager client token')
  }
  return readFileSync(path, 'utf8').trim()
}

/** Exactly one of `command` (shell) or `argv` (no shell) is allowed. */
export function resolveArgv(args) {
  const hasCommand = typeof args.command === 'string' && args.command.trim() !== ''
  const hasArgv = Array.isArray(args.argv) && args.argv.length > 0
  if (hasCommand === hasArgv) {
    throw new ToolArgsError([
      'provide exactly one of "command" (run through sh -lc) or "argv" (exact argument list)',
    ])
  }
  if (hasArgv && !args.argv.every((part) => typeof part === 'string')) {
    throw new ToolArgsError(['"argv" must contain only strings'])
  }
  return hasCommand ? ['sh', '-lc', args.command] : args.argv
}

function renderRun(view) {
  const exit = view.exit_code === null || view.exit_code === undefined ? '' : ` (exit ${view.exit_code})`
  const parts = [`${view.sandbox} ${view.status}${exit}`, view.stdout]
  if (view.stderr) parts.push(`[stderr]\n${view.stderr}`)
  if (view.stdout_truncated || view.stderr_truncated) parts.push('[output truncated]')
  return text(parts.filter((part) => part !== '').join('\n'))
}

export function apply(ctx, config) {
  const sandboxId = config?.sandboxId
  if (!SANDBOX_IDS.includes(sandboxId)) {
    throw new Error(
      `dsh-sandbox-dispatch: sandboxId must be one of ${SANDBOX_IDS.join(', ')}; got ${JSON.stringify(sandboxId)}`,
    )
  }
  if (typeof config.managerUrl !== 'string' || !/^https?:\/\//.test(config.managerUrl)) {
    throw new Error('dsh-sandbox-dispatch: managerUrl must be an http(s) base URL')
  }
  const label = `${sandboxId} ${LABELS[sandboxId]}`
  const client = new SandboxClient({
    baseUrl: config.managerUrl,
    token: readToken(config.tokenFile),
    sandboxId,
  })
  // Runtime Agents expose `session` (and `id`); some builds also carry `sessionId`.
  const session = (exec) => exec.agent?.sessionId ?? exec.agent?.session?.id ?? exec.agent?.id
  const destinations = SANDBOX_IDS.filter((id) => id !== sandboxId)

  ctx.tools.register(defineTool({
    name: 'sandbox_run',
    description:
      `Run a command inside the ${label} sandbox. That is the only environment this session can execute in; ` +
      'there is no local shell. Use cwd for a workspace-relative directory and timeout_s to bound the run.',
    parameters: {
      command: { type: 'string', description: 'Command line, run through sh -lc.' },
      argv: { type: 'array', items: { type: 'string' }, description: 'Exact argv; no shell is involved.' },
      cwd: { type: 'string', description: 'Working directory relative to /workspace.' },
      timeout_s: { type: 'number', description: 'Timeout in seconds (default 600, maximum 3600).' },
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          sandbox: { type: 'string' },
          task_id: { type: 'string' },
          status: { type: 'string' },
          exit_code: nullable({ type: 'integer' }),
          stdout: { type: 'string' },
          stderr: { type: 'string' },
          stdout_truncated: { type: 'boolean' },
          stderr_truncated: { type: 'boolean' },
        },
      },
      render: (args, value) => renderRun(value),
    },
    async execute(args, exec) {
      const view = await client.run(resolveArgv(args), {
        cwd: args.cwd,
        timeoutS: args.timeout_s,
        sessionId: session(exec),
        signal: exec.signal,
      })
      return {
        sandbox: sandboxId,
        task_id: view.task_id,
        status: view.status,
        exit_code: view.exit_code ?? null,
        stdout: view.stdout ?? '',
        stderr: view.stderr ?? '',
        stdout_truncated: Boolean(view.stdout_truncated),
        stderr_truncated: Boolean(view.stderr_truncated),
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'sandbox_read_file',
    description:
      `Read a file from the ${label} sandbox workspace. Text files are returned inline; binary files are ` +
      'reported by size and SHA-256 only.',
    parameters: {
      path: { type: 'string', required: true, description: 'Path relative to /workspace.' },
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          path: { type: 'string' },
          size: { type: 'integer' },
          sha256: { type: 'string' },
          text: nullable({ type: 'string' }),
        },
      },
      render: (args, value) => text(value.text === null
        ? `${value.path} (${value.size} bytes, binary) sha256=${value.sha256}`
        : value.text),
    },
    async execute(args, exec) {
      return client.readFile(args.path, { sessionId: session(exec), signal: exec.signal })
    },
  }))

  ctx.tools.register(defineTool({
    name: 'sandbox_status',
    description: `Report whether the ${label} sandbox is reachable and which runner boot it reports.`,
    parameters: {},
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          sandbox: { type: 'string' },
          healthy: { type: 'boolean' },
          name: nullable({ type: 'string' }),
          purpose: nullable({ type: 'string' }),
          boot_id: nullable({ type: 'string' }),
        },
      },
      render: (args, value) => text(value.healthy
        ? `${value.sandbox} healthy (${value.purpose ?? 'no purpose'}); runner boot ${value.boot_id ?? 'unknown'}`
        : `${value.sandbox} unreachable`),
    },
    async execute(args, exec) {
      const state = await client.status({ sessionId: session(exec), signal: exec.signal })
      return {
        sandbox: sandboxId,
        healthy: Boolean(state.healthy),
        name: state.name ?? null,
        purpose: state.purpose ?? null,
        boot_id: state.boot_id ?? null,
      }
    },
  }))

  ctx.tools.register(defineTool({
    name: 'sandbox_request_transfer',
    description:
      `Request that a file from the ${label} workspace be delivered to another sandbox. The transfer stays ` +
      'pending until the operator approves it; nothing is copied before then.',
    parameters: {
      path: { type: 'string', required: true, description: 'Path relative to /workspace.' },
      destination: {
        type: 'string',
        required: true,
        enum: destinations,
        description: 'Target sandbox for the file.',
      },
    },
    output: {
      schema: {
        type: 'object',
        additionalProperties: false,
        properties: {
          transfer_id: { type: 'string' },
          status: { type: 'string' },
          destination: { type: 'string' },
        },
      },
      render: (args, value) => text(
        `transfer ${value.transfer_id} ${value.status} to ${value.destination}; the operator must approve it`,
      ),
    },
    async execute(args, exec) {
      const created = await client.requestTransfer(args.path, args.destination, {
        sessionId: session(exec),
        signal: exec.signal,
      })
      return {
        transfer_id: created.transfer_id,
        status: created.status,
        destination: args.destination,
      }
    },
  }))
}
