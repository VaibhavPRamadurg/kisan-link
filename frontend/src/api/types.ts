export type HealthReport = {
  status: 'ok' | 'degraded'
  service: string
  environment: string
  database: 'ok' | 'unavailable'
  version: string
}

export type ErrorEnvelope = {
  error: {
    code: string
    message: string
    details: { loc: string; message: string; type: string }[]
  }
}
