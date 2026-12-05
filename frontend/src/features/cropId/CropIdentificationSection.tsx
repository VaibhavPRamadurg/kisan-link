import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../api/client'
import {
  fetchCropProviderStatus,
  listCropIdentifications,
  submitCropIdentification,
} from './api'
import type {
  CropIdentificationRecord,
  CropIdentificationStatus,
  CropProviderStatus,
} from './types'

const MAX_BYTES = 5 * 1024 * 1024
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp'])

const STATUS_BADGES: Record<CropIdentificationStatus, { label: string; tone: string }> = {
  completed_ai: {
    label: 'AI suggestion — unverified',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-950',
  },
  completed_demo: {
    label: 'Demo placeholder — not a verified diagnosis',
    tone: 'border-amber-300 bg-amber-50 text-amber-950',
  },
  unavailable: {
    label: 'Unavailable (no active model)',
    tone: 'border-slate-300 bg-slate-100 text-slate-900',
  },
  failed: {
    label: 'Processing failed',
    tone: 'border-red-300 bg-red-50 text-red-900',
  },
  pending: {
    label: 'Pending',
    tone: 'border-slate-300 bg-slate-100 text-slate-800',
  },
}

function formatConfidence(score: string | null): string {
  if (!score) return 'Not applicable'
  const parsed = Number(score)
  if (!Number.isFinite(parsed)) return score
  return `${(parsed * 100).toFixed(1)}% (${score})`
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function formatTimestamp(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function CropIdentificationSection() {
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [consentAccepted, setConsentAccepted] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null)

  const [records, setRecords] = useState<CropIdentificationRecord[]>([])
  const [providerStatus, setProviderStatus] = useState<CropProviderStatus | null>(null)
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    void Promise.all([
      listCropIdentifications({ limit: 10 }),
      fetchCropProviderStatus().catch(() => null),
    ])
      .then(([res, status]) => {
        if (!active) return
        setRecords(res.items)
        setNextCursor(res.next_cursor)
        setProviderStatus(status)
        setLoadError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setLoadError(
          err instanceof ApiError ? err.message : 'Unable to load crop identification history.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setSubmitError(null)
    setSubmitSuccess(null)

    if (!selectedFile) {
      setSubmitError('Choose a JPEG, PNG, or WebP crop photo before submitting.')
      return
    }
    if (selectedFile.size === 0) {
      setSubmitError('The selected file is empty.')
      return
    }
    if (selectedFile.size > MAX_BYTES) {
      setSubmitError('Image exceeds the 5.0 MiB maximum upload size.')
      return
    }
    if (selectedFile.type && !ALLOWED_MIME_TYPES.has(selectedFile.type.toLowerCase())) {
      setSubmitError('Unsupported file format. Upload a JPEG, PNG, or WebP image.')
      return
    }
    if (!consentAccepted) {
      setSubmitError('Please review and accept the privacy & storage consent notice first.')
      return
    }

    setSubmitting(true)
    try {
      const created = await submitCropIdentification(selectedFile, consentAccepted)
      setRecords((prev) => [created, ...prev])
      setSelectedFile(null)
      setConsentAccepted(false)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
      setSubmitSuccess(
        `Submission recorded (${STATUS_BADGES[created.processing_status].label}).`,
      )
    } catch (err) {
      setSubmitError(
        err instanceof ApiError ? err.message : 'Unable to submit crop image right now.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  async function handleLoadMore() {
    if (!nextCursor) return
    setLoadingMore(true)
    setLoadError(null)
    try {
      const res = await listCropIdentifications({ limit: 10, cursor: nextCursor })
      setRecords((prev) => [...prev, ...res.items])
      setNextCursor(res.next_cursor)
    } catch (err) {
      setLoadError(err instanceof ApiError ? err.message : 'Unable to load more submissions.')
    } finally {
      setLoadingMore(false)
    }
  }

  const isGeminiActive = providerStatus?.provider_name === 'gemini_vision'

  return (
    <section
      aria-labelledby="crop-id-heading"
      className="rounded-lg border border-line bg-card p-6"
    >
      <div>
        <h3 id="crop-id-heading" className="text-lg font-semibold text-ink">
          {isGeminiActive
            ? 'Crop identification (Gemini Vision AI — unverified)'
            : 'Crop identification (demo foundation)'}
        </h3>
        <p className="mt-1 text-sm text-muted">
          {isGeminiActive
            ? 'Upload a crop or produce photo for an AI-assisted visual identification suggestion.'
            : 'Upload a crop photo to test the access-controlled intake workflow.'}
        </p>
      </div>

      {isGeminiActive && providerStatus ? (
        <div
          role="note"
          className="mt-4 rounded-md border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-950"
        >
          <p className="font-semibold">
            Gemini Vision AI active ({providerStatus.model_version}) — unverified visual suggestion
            only
          </p>
          <p className="mt-1 text-xs">{providerStatus.mode_summary}</p>
        </div>
      ) : (
        <div
          role="note"
          className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
        >
          <p className="font-semibold">Demo placeholder mode — no trained AI model is active</p>
          <p className="mt-1 text-xs">
            Outputs returned right now are clearly labelled demo placeholders or unavailable states.
            Kisan Link does not perform pest or disease diagnosis and does not provide agricultural
            treatment recommendations.
          </p>
        </div>
      )}

      <form
        aria-labelledby="crop-id-form-heading"
        onSubmit={handleSubmit}
        className="mt-5 flex flex-col gap-4 rounded-md border border-line bg-paper p-4"
      >
        <h4 id="crop-id-form-heading" className="text-base font-semibold text-ink">
          Submit a crop photo
        </h4>

        <fieldset className="flex flex-col gap-3">
          <legend className="sr-only">Crop image upload and consent</legend>

          <div className="flex flex-col gap-1">
            <label htmlFor="crop-id-file" className="text-sm font-medium text-ink">
              Crop image (JPEG, PNG, or WebP, max 5 MiB) <span aria-hidden="true">*</span>
            </label>
            <input
              ref={fileInputRef}
              id="crop-id-file"
              name="file"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              required
              aria-describedby="crop-id-file-help"
              onChange={(e) => {
                setSelectedFile(e.target.files?.[0] ?? null)
                if (submitError) setSubmitError(null)
              }}
              className="rounded-md border border-line bg-card px-3 py-2 text-sm"
            />
            <span id="crop-id-file-help" className="text-xs text-muted">
              Images are validated by file signature and stored privately under your account. They
              are never displayed publicly.
            </span>
          </div>

          <div className="flex items-start gap-2 rounded-md border border-line bg-card p-3">
            <input
              id="crop-id-consent"
              name="consent_accepted"
              type="checkbox"
              required
              checked={consentAccepted}
              onChange={(e) => {
                setConsentAccepted(e.target.checked)
                if (submitError) setSubmitError(null)
              }}
              className="mt-0.5 h-4 w-4 accent-field"
            />
            <label htmlFor="crop-id-consent" className="text-xs text-ink">
              {isGeminiActive
                ? 'I consent to upload and store this crop image privately under my Kisan Link account for AI visual crop identification (processed with store=False), and I understand that AI outputs are unverified suggestions and not a certified agronomic diagnosis.'
                : 'I consent to upload and store this crop image privately under my Kisan Link account for crop identification testing, and I understand that current outputs are demo placeholders and not a verified diagnosis.'}
            </label>
          </div>
        </fieldset>

        <div aria-live="polite" className="text-sm">
          {submitError ? (
            <p className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-red-900">
              {submitError}
            </p>
          ) : null}
          {submitSuccess ? (
            <p className="rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-emerald-900">
              {submitSuccess}
            </p>
          ) : null}
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="self-start rounded-md bg-field px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
        >
          {submitting ? 'Uploading…' : 'Submit crop photo'}
        </button>
      </form>

      <div className="mt-6">
        <h4 className="text-sm font-semibold text-ink">Your recent crop identification history</h4>

        {loadError ? (
          <p
            role="alert"
            className="mt-2 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-900"
          >
            {loadError}
          </p>
        ) : null}

        {loading ? (
          <p className="mt-2 text-sm text-muted" role="status">
            Loading your crop identification submissions…
          </p>
        ) : records.length === 0 ? (
          <p className="mt-2 rounded-md border border-dashed border-line bg-paper p-4 text-sm text-muted">
            No crop photos uploaded yet.
          </p>
        ) : (
          <div className="mt-3 flex flex-col gap-3">
            {records.map((rec) => {
              const badge = STATUS_BADGES[rec.processing_status]
              return (
                <article
                  key={rec.id}
                  className="rounded-md border border-line bg-paper p-4 text-sm"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-ink">
                        {rec.predicted_crop_label ?? 'No crop prediction available'}
                      </p>
                      <p className="mt-0.5 text-xs text-muted">
                        File: {rec.original_filename} ({formatBytes(rec.file_size_bytes)}) ·{' '}
                        {formatTimestamp(rec.created_at)}
                      </p>
                    </div>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.tone}`}
                    >
                      {badge.label}
                    </span>
                  </div>

                  <dl className="mt-3 grid gap-2 text-xs text-muted sm:grid-cols-3">
                    <div>
                      <dt className="inline font-medium text-ink">Provider: </dt>
                      <dd className="inline">{rec.provider_name}</dd>
                    </div>
                    <div>
                      <dt className="inline font-medium text-ink">Model version: </dt>
                      <dd className="inline">{rec.model_version}</dd>
                    </div>
                    <div>
                      <dt className="inline font-medium text-ink">Confidence: </dt>
                      <dd className="inline">{formatConfidence(rec.confidence_score)}</dd>
                    </div>
                  </dl>

                  {rec.visual_observations.length > 0 ? (
                    <div className="mt-2 rounded border border-line bg-card px-2.5 py-1.5 text-xs">
                      <p className="font-medium text-ink">Visual observations:</p>
                      <ul className="mt-1 list-disc pl-4 text-muted">
                        {rec.visual_observations.map((obs) => (
                          <li key={obs}>{obs}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {rec.error_message ? (
                    <p className="mt-2 rounded border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs text-red-900">
                      Error ({rec.error_code ?? 'ERROR'}): {rec.error_message}
                    </p>
                  ) : null}

                  <p className="mt-2 rounded border border-amber-200 bg-amber-50/70 px-2.5 py-1.5 text-xs text-amber-950">
                    {rec.disclaimer_text}
                  </p>

                  {rec.processing_status === 'completed_ai' && rec.predicted_crop_label ? (
                    <div className="mt-2.5 flex justify-end">
                      <Link
                        to="/farmer?tab=listings"
                        className="inline-flex items-center rounded-md border border-field/40 bg-card px-3 py-1 text-xs font-semibold text-field-dark hover:bg-field hover:text-white"
                      >
                        List this crop in Marketplace →
                      </Link>
                    </div>
                  ) : null}
                </article>
              )
            })}
          </div>
        )}

        {nextCursor ? (
          <button
            type="button"
            onClick={handleLoadMore}
            disabled={loadingMore}
            className="mt-4 rounded-md border border-line bg-paper px-4 py-2 text-sm font-medium text-ink hover:bg-line/40 disabled:opacity-60"
          >
            {loadingMore ? 'Loading more…' : 'Load more submissions'}
          </button>
        ) : null}
      </div>
    </section>
  )
}
