import { useEffect, useState } from 'react'
import { loadHealth, type HealthResult } from '../api/health'

type PanelState =
  | { kind: 'loading' }
  | { kind: 'failed'; message: string }
  | HealthResult

export function HealthPanel() {
  const [state, setState] = useState<PanelState>({ kind: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    loadHealth(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setState(result)
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return
        }
        const message = error instanceof Error ? error.message : 'The health check failed.'
        setState({ kind: 'failed', message })
      })

    return () => controller.abort()
  }, [attempt])

  return (
    <section aria-labelledby="health-heading" className="rounded-lg border border-line bg-card p-5">
      <div className="flex items-start justify-between gap-4">
        <h2 id="health-heading" className="text-lg font-semibold">
          API health
        </h2>
        <button
          type="button"
          className="min-h-11 rounded-md bg-field px-4 text-sm font-semibold text-white hover:bg-field-dark"
          onClick={() => {
            setState({ kind: 'loading' })
            setAttempt((value) => value + 1)
          }}
        >
          Check again
        </button>
      </div>
      <div className="mt-4" aria-live="polite">
        <HealthBody state={state} />
      </div>
    </section>
  )
}

function HealthBody({ state }: { state: PanelState }) {
  if (state.kind === 'loading') {
    return <p className="text-muted">Checking the API and database.</p>
  }
  if (state.kind === 'unreachable') {
    return (
      <p>
        The API is not running. Start it on port 8000, then check again. This is a connection
        failure, not a successful empty result.
      </p>
    )
  }
  if (state.kind === 'failed') {
    return <p>{state.message}</p>
  }
  if (state.kind === 'degraded') {
    return (
      <p>
        The API process is running and the database is not reachable. Start PostgreSQL before
        using later features. Version {state.report.version}.
      </p>
    )
  }
  return (
    <p>
      The API and database are reachable. Environment {state.report.environment}. Version{' '}
      {state.report.version}. No marketplace data is served by this check.
    </p>
  )
}
