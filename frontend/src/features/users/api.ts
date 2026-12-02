import { requestJson } from '../../api/client'
import type {
  Address,
  AddressCreateInput,
  AddressUpdateInput,
  Profile,
  ProfileUpdateInput,
} from './types'

export function fetchMyProfile(signal?: AbortSignal): Promise<Profile> {
  return requestJson<Profile>('/api/v1/users/me/profile', {
    method: 'GET',
    auth: true,
    signal,
  })
}

export function updateMyProfile(input: ProfileUpdateInput): Promise<Profile> {
  return requestJson<Profile>('/api/v1/users/me/profile', {
    method: 'PATCH',
    body: input,
    auth: true,
  })
}

export function fetchMyAddresses(signal?: AbortSignal): Promise<Address[]> {
  return requestJson<Address[]>('/api/v1/users/me/addresses', {
    method: 'GET',
    auth: true,
    signal,
  })
}

export function createMyAddress(input: AddressCreateInput): Promise<Address> {
  return requestJson<Address>('/api/v1/users/me/addresses', {
    method: 'POST',
    body: input,
    auth: true,
  })
}

export function updateMyAddress(id: string, input: AddressUpdateInput): Promise<Address> {
  return requestJson<Address>(`/api/v1/users/me/addresses/${id}`, {
    method: 'PATCH',
    body: input,
    auth: true,
  })
}

export function deleteMyAddress(id: string): Promise<void> {
  return requestJson<void>(`/api/v1/users/me/addresses/${id}`, {
    method: 'DELETE',
    auth: true,
  })
}
