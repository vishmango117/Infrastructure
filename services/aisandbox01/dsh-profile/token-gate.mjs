#!/usr/bin/env node
/**
 * Bootstrap and reverse proxy for the SSO path.
 *
 * Reached only through the authenticating proxy (oauth2-proxy), never directly from a browser.
 * `GET /` with no query completes DSH's launch-token exchange invisibly: without a DSH session cookie
 * it redirects to `/?token=<launch token>`, and with one it sends the browser to `/index.html`.
 * Every other request is proxied to the DSH listener with the browser's Host preserved, so DSH's
 * trust fence sees the configured authority. The token is read from a 0600 file and never logged.
 */
import { readFileSync } from 'node:fs'
import http from 'node:http'
import https from 'node:https'

const upstream = new URL(process.env.DSH_UPSTREAM ?? 'https://127.0.0.1:3080')
const tokenFile = process.env.LAUNCH_TOKEN_FILE ?? '/run/dsh/launch-token'
const port = Number(process.env.PORT ?? 8081)
const insecure = process.env.DSH_UPSTREAM_INSECURE !== 'false'
const transport = upstream.protocol === 'https:' ? https : http

function launchToken() {
  try {
    return readFileSync(tokenFile, 'utf8').trim()
  } catch {
    return ''
  }
}

function hasDshCookie(header = '') {
  return header.split(';').some((part) => part.trim().startsWith('dsh-auth-'))
}

function exchange(token, host) {
  // Complete DSH's token exchange on the user's behalf: the token never reaches the browser or a log.
  // The explicit Host matters: DSH binds the session cookie to the authority it saw, and `fetch` would
  // send the upstream address instead, minting a cookie the browser could never use.
  return new Promise((resolve, reject) => {
    const request = transport.request(
      {
        protocol: upstream.protocol,
        hostname: upstream.hostname,
        port: upstream.port,
        path: `/?token=${encodeURIComponent(token)}`,
        method: 'GET',
        headers: { host },
        rejectUnauthorized: !insecure,
      },
      (response) => {
        response.resume()
        const raw = response.headers['set-cookie'] ?? []
        resolve(Array.isArray(raw) ? raw : [raw])
      },
    )
    request.on('error', reject)
    request.end()
  })
}

const server = http.createServer(async (request, response) => {
  const url = new URL(request.url, 'http://gate.invalid')

  if (request.method === 'GET' && url.pathname === '/' && url.search === '') {
    if (hasDshCookie(request.headers.cookie)) {
      response.writeHead(302, { location: '/index.html', 'cache-control': 'no-store' })
      return response.end()
    }
    const token = launchToken()
    if (!token) {
      response.writeHead(503, { 'content-type': 'text/plain' })
      return response.end('launch token not ready')
    }
    try {
      const cookies = await exchange(token, request.headers.host ?? upstream.host)
      const headers = { location: '/index.html', 'cache-control': 'no-store' }
      if (cookies.length) headers['set-cookie'] = cookies
      response.writeHead(302, headers)
      return response.end()
    } catch (error) {
      response.writeHead(502, { 'content-type': 'text/plain' })
      return response.end(`gate exchange failed: ${error.message}`)
    }
  }

  if (url.pathname === '/healthz') {
    response.writeHead(200, { 'content-type': 'text/plain' })
    return response.end('ok')
  }

  const proxied = transport.request(
    {
      protocol: upstream.protocol,
      hostname: upstream.hostname,
      port: upstream.port,
      path: request.url,
      method: request.method,
      headers: { ...request.headers, host: request.headers.host ?? upstream.host },
      rejectUnauthorized: !insecure,
    },
    (upstreamResponse) => {
      response.writeHead(upstreamResponse.statusCode ?? 502, upstreamResponse.headers)
      upstreamResponse.pipe(response)
    },
  )
  proxied.on('error', (error) => {
    if (!response.headersSent) response.writeHead(502, { 'content-type': 'text/plain' })
    response.end(`gate upstream error: ${error.message}`)
  })
  request.pipe(proxied)
})

// The UI keeps a WebSocket to DSH; without this the client sits in "Reconnecting..." and workspace
// actions look dead. Relay the upgrade byte-for-byte in both directions.
server.on('upgrade', (request, socket, head) => {
  const proxied = transport.request({
    protocol: upstream.protocol,
    hostname: upstream.hostname,
    port: upstream.port,
    path: request.url,
    method: request.method,
    headers: { ...request.headers, host: request.headers.host ?? upstream.host },
    rejectUnauthorized: !insecure,
  })

  proxied.on('upgrade', (upstreamResponse, upstreamSocket, upstreamHead) => {
    const lines = [`HTTP/1.1 101 ${upstreamResponse.statusMessage ?? 'Switching Protocols'}`]
    for (const [name, value] of Object.entries(upstreamResponse.headers)) {
      if (Array.isArray(value)) for (const entry of value) lines.push(`${name}: ${entry}`)
      else if (value !== undefined) lines.push(`${name}: ${value}`)
    }
    socket.write(`${lines.join('\r\n')}\r\n\r\n`)
    if (upstreamHead?.length) socket.write(upstreamHead)
    if (head?.length) upstreamSocket.write(head)
    upstreamSocket.pipe(socket)
    socket.pipe(upstreamSocket)
    upstreamSocket.on('error', () => socket.destroy())
    socket.on('error', () => upstreamSocket.destroy())
  })

  proxied.on('response', () => socket.end())
  proxied.on('error', () => socket.destroy())
  proxied.end()
})

server.listen(port, '0.0.0.0', () => {
  console.log(`token-gate listening on :${port} -> ${upstream.origin}`)
})
