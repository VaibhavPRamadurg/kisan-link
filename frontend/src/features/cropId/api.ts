import { requestJson } from '../../api/client'
import type {
  CropIdentificationListResponse,
  CropIdentificationRecord,
  CropProviderStatus,
} from './types'

export function fetchCropProviderStatus(): Promise<CropProviderStatus> {
  return requestJson<CropProviderStatus>('/api/v1/crop-identifications/provider-status', {
    auth: true,
  })
}

export async function submitCropIdentification(
  file: File,
  consentAccepted: boolean,
): Promise<CropIdentificationRecord> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('consent_accepted', consentAccepted ? 'true' : 'false')
  return requestJson<CropIdentificationRecord>('/api/v1/crop-identifications', {
    method: 'POST',
    body: formData,
    auth: true,
  })
}

export async function listCropIdentifications(params?: {
  limit?: number
  cursor?: string
}): Promise<CropIdentificationListResponse> {
  const sp = new URLSearchParams()
  if (params?.limit) sp.set('limit', String(params.limit))
  if (params?.cursor) sp.set('cursor', params.cursor)
  const qs = sp.toString()
  return requestJson<CropIdentificationListResponse>(
    `/api/v1/crop-identifications${qs ? `?${qs}` : ''}`,
    { auth: true },
  )
}
