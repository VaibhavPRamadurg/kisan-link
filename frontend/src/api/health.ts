import { ApiError, fetchApi } from './client'
import type { HealthReport } from './types'

export type HealthResult =
  | { kind: 'ok'; report: HealthReport }
  | { kind: 'degraded'; report: HealthReport }
  | { kind: 'unreachable' }

function isHealthReport(value: unknown): value is HealthReport {
  if (typeof value !== 'object' || value === null) {
    return false
  }
  const report = value as Record<string, unknown>
  return (
    (report.status === 'ok' || report.status === 'degraded') &&
    typeof report.service === 'string' &&
    typeof report.environment === 'string' &&
    (report.database === 'ok' || report.database === 'unavailable') &&
    typeof report.version === 'string'
  )
}

export async function loadHealth(signal?: AbortSignal): Promise<HealthResult> {
  let response: Response
  try {
    response = await fetchApi('/api/v1/health', signal)
  } catch (error) {
    if (error instanceof ApiError && error.status === 0) {
      return { kind: 'unreachable' }
    }
    throw error
  }

  let payload: unknown
  try {
    payload = await response.json()
  } catch {
    throw new ApiError('The health check returned an unreadable response.', response.status)
  }

  if (!isHealthReport(payload)) {
    throw new ApiError('The health check returned an unexpected response.', response.status)
  }
  if (response.status === 503 || payload.database !== 'ok') {
    return { kind: 'degraded', report: payload }
  }
  if (!response.ok) {
    throw new ApiError('The health check failed.', response.status)
  }
  return { kind: 'ok', report: payload }
}
