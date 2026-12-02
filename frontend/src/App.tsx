import { HealthPanel } from './components/HealthPanel'

const notBuilt = [
  'Accounts and roles',
  'Produce listings',
  'Market prices',
  'Crop identification',
  'Orders and simulated payment',
  'Shared delivery',
]

export default function App() {
  return (
    <div className="mx-auto flex min-h-svh max-w-3xl flex-col px-5 py-8">
      <header className="border-b border-line pb-6">
        <p className="text-sm font-semibold tracking-wide text-field uppercase">Kisan Link</p>
        <h1 className="mt-2 text-4xl font-semibold tracking-tight">Foundation build</h1>
        <p className="mt-3 max-w-2xl text-lg text-muted">
          A marketplace and support platform for farmers, consumers, and administrators. This
          local build only proves the web app, API, and database start.
        </p>
      </header>

      <main className="flex flex-1 flex-col gap-6 py-6">
        <HealthPanel />
        <section aria-labelledby="scope-heading" className="rounded-lg border border-line bg-card p-5">
          <h2 id="scope-heading" className="text-lg font-semibold">
            Not built yet
          </h2>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2">
            {notBuilt.map((item) => (
              <li key={item} className="rounded-md bg-paper px-3 py-2 text-sm">
                {item}
              </li>
            ))}
          </ul>
          <p className="mt-4 text-sm text-muted">
            Prices, crop identification, delivery, and payments do not have results to show. Nothing
            on this page is a live market quote, a diagnosis, or a payment.
          </p>
        </section>
      </main>

      <footer className="border-t border-line pt-4 text-sm text-muted">
        Phase 0. Product work starts only after this foundation is accepted.
      </footer>
    </div>
  )
}
