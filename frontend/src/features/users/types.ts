export interface Profile {
  id: string
  user_id: string
  full_name: string
  phone: string | null
  farm_name: string | null
  bio: string | null
  created_at: string
  updated_at: string
}

export interface ProfileUpdateInput {
  full_name?: string
  phone?: string | null
  farm_name?: string | null
  bio?: string | null
}

export interface Address {
  id: string
  label: string
  line1: string
  line2: string | null
  city: string
  district: string
  state: string
  postal_code: string
  latitude: string | null
  longitude: string | null
  is_default: boolean
  created_at: string
  updated_at: string
}

export interface AddressCreateInput {
  label: string
  line1: string
  line2?: string | null
  city: string
  district: string
  state: string
  postal_code: string
  latitude?: string | null
  longitude?: string | null
  is_default?: boolean
}

export type AddressUpdateInput = Partial<AddressCreateInput>
