/** Minimal sandbox-manager stub for plugin unit tests (node:http, no dependencies). */
import http from 'node:http'

export async function startStub(options = {}) {
  const state = {
    requests: [],
    taskViews: [...(options.taskViews ?? [{ task_id: 't1', status: 'succeeded', exit_code: 0, stdout: 'ok', stderr: '', stdout_truncated: false, stderr_truncated: false }])],
    files: { ...(options.files ?? {}) },
    fail: options.fail ?? null,
    cancelled: [],
    transfers: [],
  }
  const server = http.createServer((request, response) => {
    let body = ''
    request.on('data', (chunk) => { body += chunk })
    request.on('end', () => {
      const url = new URL(request.url, 'http://stub')
      const parsed = body === '' ? null : JSON.parse(body)
      state.requests.push({ method: request.method, url: request.url, headers: request.headers, body: parsed })
      const send = (status, payload, type = 'application/json') => {
        const data = Buffer.isBuffer(payload) ? payload
          : typeof payload === 'string' ? payload : JSON.stringify(payload)
        response.writeHead(status, { 'content-type': type, 'content-length': data.length })
        response.end(data)
      }
      const failure = state.fail?.(request.method, url.pathname)
      if (failure) return send(failure.status, { error: failure.error })
      if (request.method === 'POST' && /^\/v1\/sandboxes\/[^/]+\/tasks$/.test(url.pathname)) {
        return send(202, { task_id: 't1', sandbox: 'SB2' })
      }
      if (request.method === 'GET' && url.pathname === '/v1/tasks/t1') {
        const view = state.taskViews.length > 1 ? state.taskViews.shift() : state.taskViews[0]
        return send(200, view)
      }
      if (request.method === 'POST' && url.pathname === '/v1/tasks/t1/cancel') {
        state.cancelled.push(true)
        return send(200, { task_id: 't1', status: 'cancelled' })
      }
      if (request.method === 'GET' && /\/files$/.test(url.pathname)) {
        const data = state.files[url.searchParams.get('path')]
        if (!data) return send(404, { error: { code: 'not_found', message: 'no such file' } })
        return send(200, data, 'application/octet-stream')
      }
      if (request.method === 'GET' && /^\/v1\/sandboxes\/[^/]+$/.test(url.pathname)) {
        return send(200, { id: 'SB2', healthy: true, name: 'Research', purpose: 'web research', boot_id: 'boot-1' })
      }
      if (request.method === 'POST' && url.pathname === '/v1/transfers') {
        state.transfers.push(parsed)
        return send(201, { transfer_id: 'x1', status: 'pending' })
      }
      return send(404, { error: { code: 'not_found', message: 'no route' } })
    })
  })
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve))
  return {
    baseUrl: `http://127.0.0.1:${server.address().port}`,
    state,
    close: () => new Promise((resolve) => server.close(resolve)),
  }
}
