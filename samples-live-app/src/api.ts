import type { EncodeResult, CrossfadeResult, MixResult, MixCrossfadeResult } from './types'

const API = 'http://localhost:8000'

async function post<T>(path: string, body: object): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API error ${res.status}: ${text}`)
  }
  return res.json() as Promise<T>
}

export async function encode(smiles: string): Promise<EncodeResult> {
  return post<EncodeResult>('/encode', { smiles })
}

export async function crossfade(
  smiles_a: string,
  smiles_b: string,
  t: number
): Promise<CrossfadeResult> {
  return post<CrossfadeResult>('/crossfade', { smiles_a, smiles_b, t })
}

export async function mix(
  smiles: string,
  low: number,
  mid: number,
  high: number
): Promise<MixResult> {
  return post<MixResult>('/mix', { smiles, low, mid, high })
}

export async function mixCrossfade(
  smiles_a: string,
  smiles_b: string,
  t: number,
  low: number,
  mid: number,
  high: number
): Promise<MixCrossfadeResult> {
  return post<MixCrossfadeResult>('/mix_crossfade', { smiles_a, smiles_b, t, low, mid, high })
}

export async function nearest(
  descriptors_norm: Record<string, number>,
  eq_low = 1.0,
  eq_mid = 1.0,
  eq_high = 1.0
): Promise<{ smiles: string; selfies: string; distance: number; descriptors_norm: Record<string, number> }> {
  return post('/nearest', { descriptors_norm, eq_low, eq_mid, eq_high })
}

export async function health(): Promise<{
  status: string
  token_map_size: number
  drugbank_size: number
}> {
  const res = await fetch(`${API}/health`)
  if (!res.ok) throw new Error(`Health check failed: ${res.status}`)
  return res.json()
}
