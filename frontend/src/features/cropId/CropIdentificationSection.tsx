import { Camera, CheckCircle2, Info, Sparkles, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { ApiError } from '../../api/client'
import { useLanguage } from '../i18n/useLanguage'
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
    label: 'AI suggestion — please verify',
    tone: 'border-emerald-300 bg-emerald-50 text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200',
  },
  completed_demo: {
    label: 'Sample preview — not a real diagnosis',
    tone: 'border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200',
  },
  unavailable: {
    label: 'Scanner unavailable right now',
    tone: 'border-slate-300 bg-slate-100 text-slate-900 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-200',
  },
  failed: {
    label: 'Could not read photo',
    tone: 'border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200',
  },
  pending: {
    label: 'Checking photo…',
    tone: 'border-slate-300 bg-slate-100 text-slate-800 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-200',
  },
}

function formatConfidencePercent(score: string | null): string | null {
  if (!score) return null
  const parsed = Number(score)
  if (!Number.isFinite(parsed)) return null
  return `${Math.round(parsed * 100)}% match`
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
  const { t } = useLanguage()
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
        setLoadError(err instanceof ApiError ? err.message : 'Unable to load your crop scans.')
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
      setSubmitError('Choose a JPEG, PNG, or WebP crop photo first.')
      return
    }
    if (selectedFile.size === 0) {
      setSubmitError('The selected file is empty.')
      return
    }
    if (selectedFile.size > MAX_BYTES) {
      setSubmitError('Please pick a photo smaller than 5 MB.')
      return
    }
    if (selectedFile.type && !ALLOWED_MIME_TYPES.has(selectedFile.type.toLowerCase())) {
      setSubmitError('Please upload a JPEG, PNG, or WebP photo.')
      return
    }
    if (!consentAccepted) {
      setSubmitError('Please tick the permission checkbox before scanning your photo.')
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
      setSubmitSuccess(`Photo scanned (${STATUS_BADGES[created.processing_status].label}).`)
    } catch (err) {
      setSubmitError(
        err instanceof ApiError ? err.message : 'Unable to scan this photo right now.',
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
      setLoadError(err instanceof ApiError ? err.message : 'Unable to load older scans.')
    } finally {
      setLoadingMore(false)
    }
  }

  const isAiActive = providerStatus?.provider_name === 'gemini_vision'

  return (
    <section
      aria-labelledby="crop-id-heading"
      className="rounded-2xl border border-line bg-card p-6 shadow-xs"
    >
      <div className="flex flex-wrap items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-field/12 text-field-ink">
          <Camera className="h-5 w-5" aria-hidden="true" />
        </span>
        <div>
          <h3 id="crop-id-heading" className="text-xl font-bold text-ink">
            {isAiActive ? t('cropId.aiHeading') : t('cropId.demoHeading')}
          </h3>
          <p className="mt-1 text-sm text-muted">
            {isAiActive ? t('cropId.aiSubtitle') : t('cropId.demoSubtitle')}
          </p>
        </div>
      </div>

      {isAiActive ? (
        <div
          role="note"
          className="mt-4 flex items-start gap-2.5 rounded-xl border border-emerald-300/80 bg-emerald-50/80 p-3.5 text-sm text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950/45 dark:text-emerald-100"
        >
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-field-ink" aria-hidden="true" />
          <div>
            <p className="font-semibold">AI visual helper — please double-check the crop name</p>
            <p className="mt-0.5 text-xs opacity-90">
              Suggestions help you list produce faster. This scanner does not diagnose pests, plant
              diseases, or recommend treatments.
            </p>
          </div>
        </div>
      ) : (
        <div
          role="note"
          className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-300/80 bg-amber-50/85 p-3.5 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/45 dark:text-amber-100"
        >
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-clay" aria-hidden="true" />
          <div>
            <p className="font-semibold">{t('cropId.demoBannerTitle')}</p>
            <p className="mt-0.5 text-xs opacity-90">
              Results shown right now are sample placeholders, not a verified crop or disease check.
              Kisan Link does not diagnose pests or recommend treatments.
            </p>
          </div>
        </div>
      )}

      <form
        aria-labelledby="crop-id-form-heading"
        onSubmit={handleSubmit}
        className="mt-5 flex flex-col gap-4 rounded-xl border border-line bg-paper p-5"
      >
        <h4 id="crop-id-form-heading" className="text-base font-semibold text-ink">
          {t('cropId.submitHeading')}
        </h4>

        <fieldset className="flex flex-col gap-3.5">
          <legend className="sr-only">Crop photo upload and permission</legend>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="crop-id-file" className="text-sm font-medium text-ink">
              {t('cropId.fileLabel')} <span aria-hidden="true">*</span>
            </label>
            <div className="rounded-xl border border-dashed border-line bg-card p-3.5 transition hover:border-field/50">
              <div className="flex items-center gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-field/10 text-field-ink">
                  <Upload className="h-4 w-4" aria-hidden="true" />
                </span>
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
                  className="w-full cursor-pointer text-sm text-ink file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-field/12 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-field-ink hover:file:bg-field/20"
                />
              </div>
            </div>
            <span id="crop-id-file-help" className="text-xs text-muted">
              Your photo stays private in your account and is never shown publicly to buyers.
            </span>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-line bg-card p-3.5">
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
              className="mt-0.5 h-4 w-4 cursor-pointer accent-field"
            />
            <label htmlFor="crop-id-consent" className="cursor-pointer text-xs leading-relaxed text-ink">
              {isAiActive
                ? 'I agree to save this crop photo privately in my account for visual crop identification, and I understand the suggestion is unverified and not a plant disease diagnosis.'
                : 'I agree to save this crop photo privately in my account, and I understand current results are sample placeholders and not a verified diagnosis.'}
            </label>
          </div>
        </fieldset>

        <div aria-live="polite" className="text-sm">
          {submitError ? (
            <p className="rounded-xl border border-red-300 bg-red-50 px-3.5 py-2.5 text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200">
              {submitError}
            </p>
          ) : null}
          {submitSuccess ? (
            <p className="flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-3.5 py-2.5 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              {submitSuccess}
            </p>
          ) : null}
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex cursor-pointer items-center gap-2 self-start rounded-xl bg-field px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-field-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          <Camera className="h-4 w-4" aria-hidden="true" />
          {submitting ? t('cropId.uploading') : t('cropId.submitBtn')}
        </button>
      </form>

      <div className="mt-6">
        <h4 className="text-sm font-semibold text-ink">{t('cropId.historyHeading')}</h4>

        {loadError ? (
          <p
            role="alert"
            className="mt-2 rounded-xl border border-red-300 bg-red-50 px-3.5 py-2.5 text-sm text-red-900 dark:border-red-800 dark:bg-red-950/60 dark:text-red-200"
          >
            {loadError}
          </p>
        ) : null}

        {loading ? (
          <p className="mt-2 text-sm text-muted" role="status">
            Loading your recent crop scans…
          </p>
        ) : records.length === 0 ? (
          <p className="mt-2 rounded-xl border border-dashed border-line bg-paper p-5 text-sm text-muted">
            No crop photos scanned yet. Upload a clear harvest photo above to get started.
          </p>
        ) : (
          <div className="mt-3 flex flex-col gap-3">
            {records.map((rec) => {
              const badge = STATUS_BADGES[rec.processing_status]
              const matchLabel = formatConfidencePercent(rec.confidence_score)

              return (
                <article
                  key={rec.id}
                  className="rounded-xl border border-line bg-paper p-4 text-sm transition hover:border-field/40"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-display text-base font-bold text-ink">
                          {rec.predicted_crop_label ?? 'No crop identified yet'}
                        </p>
                        {matchLabel ? (
                          <span className="rounded-full bg-field/12 px-2 py-0.5 text-xs font-semibold text-field-ink">
                            {matchLabel}
                          </span>
                        ) : null}
                      </div>
                      <p className="mt-0.5 text-xs text-muted">{formatTimestamp(rec.created_at)}</p>
                    </div>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.tone}`}
                    >
                      {badge.label}
                    </span>
                  </div>

                  {rec.visual_observations.length > 0 ? (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {rec.visual_observations.map((obs) => (
                        <span
                          key={obs}
                          className="rounded-lg border border-line bg-card px-2.5 py-1 text-xs text-ink"
                        >
                          {obs}
                        </span>
                      ))}
                    </div>
                  ) : null}

                  {rec.error_message ? (
                    <p className="mt-3 rounded-lg border border-amber-300/80 bg-amber-50/80 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
                      {rec.error_message}
                    </p>
                  ) : null}

                  <p className="mt-3 text-xs leading-relaxed text-muted">{rec.disclaimer_text}</p>

                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line/70 pt-2.5">
                    <details className="text-xs text-muted">
                      <summary className="cursor-pointer font-medium hover:text-ink">
                        Scan details
                      </summary>
                      <p className="mt-1 text-[11px]">
                        Photo: {rec.original_filename} ({formatBytes(rec.file_size_bytes)}) ·
                        Source: {rec.provider_name} ({rec.model_version})
                      </p>
                    </details>

                    {rec.processing_status === 'completed_ai' && rec.predicted_crop_label ? (
                      <Link
                        to="/farmer?tab=listings"
                        className="inline-flex items-center rounded-lg border border-field/40 bg-card px-3 py-1.5 text-xs font-semibold text-field-ink transition hover:bg-field hover:text-white"
                      >
                        {t('cropId.listThisCrop')}
                      </Link>
                    ) : null}
                  </div>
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
            className="mt-4 cursor-pointer rounded-xl border border-line bg-paper px-4 py-2 text-sm font-medium text-ink transition hover:bg-surface disabled:opacity-60"
          >
            {loadingMore ? 'Loading older scans…' : 'Load more scans'}
          </button>
        ) : null}
      </div>
    </section>
  )
}
