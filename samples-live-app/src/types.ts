export interface Channels {
  low: number
  mid: number
  high: number
}

export interface EncodeResult {
  smiles: string
  selfies: string
  key: string
  beat_family: string
  mode?: string
  channels?: Channels
  descriptors_raw: Record<string, number>
  descriptors_norm: Record<string, number>
  midi_files: Record<string, string>
}

export interface CrossfadeResult extends EncodeResult {
  selfies_a: string
  selfies_b: string
  t: number
}

export interface MixResult {
  smiles: string
  wav: string
  low: number
  mid: number
  high: number
}

export interface MixCrossfadeResult {
  smiles_a: string
  smiles_b: string
  t: number
  wav: string
  low: number
  mid: number
  high: number
}

export interface DeckState {
  result: EncodeResult
  isPlaying: boolean
  volume: number
}

export interface MidiMapping {
  crossfader?: number
  eqLow?: number
  eqMid?: number
  eqHigh?: number
  volumeA?: number
  volumeB?: number
}
