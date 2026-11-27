/** Container healthcheck: the Web listener answers on its bind address (401 without a token is fine). */
const port = process.env.DSH_PORT ?? '3080'
const host = process.env.DSH_HOST_ADDRESS ?? '127.0.0.1'
try {
  const response = await fetch(`http://${host}:${port}/`)
  process.exit(response.status < 500 ? 0 : 1)
} catch (error) {
  console.error(`unhealthy: ${error.message}`)
  process.exit(1)
}
