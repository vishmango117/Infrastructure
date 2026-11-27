/**
 * HTTP client for the sandbox manager, scoped to the sandbox this plugin instance is bound to.
 * The caller never chooses a sandbox or a manager address: both come from plugin configuration.
 */
import { createHash } from 'node:crypto'

import { HarnessError } from '@deepseek-ai/dsh-llm'

const TERMINAL = new Set(['succeeded', 'failed', 'timed_out', 'cancelled', 'lost'])

/** A manager refusal, carrying a stable `SANDBOX_*` code derived from the manager's error code. */
export class SandboxError extends HarnessError {}

export function errorCode(managerCode) {
  return `SANDBOX_${String(managerCode).replace(/^sandbox_/, '').toUpperCase()}`
}

function abortError() {
  const error = new Error('aborted')
  error.name = 'AbortError'
  return error
}

export class SandboxClient {
  constructor({ baseUrl, token, sandboxId, fetchImpl = globalThis.fetch, poll = {} }) {
    this.baseUrl = String(baseUrl).replace(/\/+$/, '')
    this.token = token
    this.sandboxId = sandboxId
    this.fetch = fetchImpl
    this.poll = { initialMs: poll.initialMs ?? 1000, maxMs: poll.maxMs ?? 5000 }
  }

  headers(sessionId) {
    const headers = { authorization: `Bearer ${this.token}` }
    if (sessionId) headers['x-dsh-session'] = sessionId
    return headers
  }

  async request(method, path, { body, sessionId, signal } = {}) {
    const init = { method, headers: this.headers(sessionId), signal }
    if (body !== undefined) {
      init.headers['content-type'] = 'application/json'
      init.body = JSON.stringify(body)
    }
    let response
    try {
      response = await this.fetch(this.baseUrl + path, init)
    } catch (error) {
      if (signal?.aborted) throw abortError()
      throw new SandboxError(
        `${this.sandboxId}: manager unreachable at ${this.baseUrl} (${error.message})`,
        errorCode('sandbox_unavailable'),
      )
    }
    if (response.ok) return response
    let code = 'invalid_request'
    let message = `HTTP ${response.status}`
    try {
      const payload = await response.json()
      code = payload?.error?.code ?? code
      message = payload?.error?.message ?? message
    } catch {
      /* a non-JSON refusal keeps the status-derived message */
    }
    throw new SandboxError(`${this.sandboxId}: ${code} (${message})`, errorCode(code))
  }

  async json(method, path, options) {
    return (await this.request(method, path, options)).json()
  }

  status({ sessionId, signal } = {}) {
    return this.json('GET', `/v1/sandboxes/${this.sandboxId}`, { sessionId, signal })
  }

  async run(argv, { cwd, stdin, timeoutS, sessionId, signal } = {}) {
    const body = { argv }
    if (cwd) body.cwd = cwd
    if (stdin !== undefined && stdin !== null) body.stdin = stdin
    if (timeoutS !== undefined && timeoutS !== null) body.timeout_s = timeoutS
    const started = await this.json('POST', `/v1/sandboxes/${this.sandboxId}/tasks`, {
      body, sessionId, signal,
    })
    return this.wait(started.task_id, sessionId, signal)
  }

  async wait(taskId, sessionId, signal) {
    let delay = this.poll.initialMs
    try {
      for (;;) {
        const view = await this.json('GET', `/v1/tasks/${taskId}`, { sessionId, signal })
        if (TERMINAL.has(view.status)) return view
        await this.sleep(delay, signal)
        delay = Math.min(delay * 2, this.poll.maxMs)
      }
    } catch (error) {
      if (error?.name === 'AbortError' || signal?.aborted) {
        await this.cancel(taskId, sessionId).catch(() => {})
        throw abortError()
      }
      throw error
    }
  }

  async cancel(taskId, sessionId) {
    await this.request('POST', `/v1/tasks/${taskId}/cancel`, { body: undefined, sessionId })
    return { cancelled: true }
  }

  async readFile(path, { sessionId, signal } = {}) {
    const response = await this.request(
      'GET',
      `/v1/sandboxes/${this.sandboxId}/files?path=${encodeURIComponent(path)}`,
      { sessionId, signal },
    )
    const bytes = Buffer.from(await response.arrayBuffer())
    const text = bytes.toString('utf8')
    const isText = !bytes.includes(0) && Buffer.from(text, 'utf8').equals(bytes)
    return {
      path,
      size: bytes.length,
      sha256: createHash('sha256').update(bytes).digest('hex'),
      text: isText ? text : null,
    }
  }

  requestTransfer(path, destination, { sessionId, signal } = {}) {
    return this.json('POST', '/v1/transfers', {
      body: { source: this.sandboxId, target: destination, path },
      sessionId,
      signal,
    })
  }

  sleep(ms, signal) {
    return new Promise((resolve, reject) => {
      if (signal?.aborted) return reject(abortError())
      const onAbort = () => {
        clearTimeout(timer)
        reject(abortError())
      }
      const timer = setTimeout(() => {
        signal?.removeEventListener('abort', onAbort)
        resolve()
      }, ms)
      signal?.addEventListener('abort', onAbort, { once: true })
    })
  }
}
