export type CropIdentificationStatus =
  | 'pending'
  | 'completed_demo'
  | 'completed_ai'
  | 'unavailable'
  | 'failed'

export interface CropIdentificationRecord {
  id: string
  user_id: string
  original_filename: string
  content_type: string
  file_size_bytes: number
  sha256_hex: string
  consent_accepted: boolean
  processing_status: CropIdentificationStatus
  is_fallback: boolean
  provider_name: string
  model_version: string
  predicted_crop_label: string | null
  confidence_score: string | null
  visual_observations: string[]
  disclaimer_text: string
  error_code: string | null
  error_message: string | null
  image_url: string
  created_at: string
  updated_at: string
}

export interface CropIdentificationListResponse {
  items: CropIdentificationRecord[]
  next_cursor: string | null
}

export interface CropProviderStatus {
  provider_name: string
  model_version: string
  is_fallback: boolean
  mode_summary: string
}
