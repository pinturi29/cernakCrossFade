import { useState, useRef } from 'react'
import type { DeckState, EncodeResult } from '../types'
import { encode } from '../api'
import { MoleculeCanvas } from './MoleculeCanvas'
import { DescriptorBars } from './DescriptorBars'

interface DeckProps {
  label: 'A' | 'B'
  state: DeckState | null
  onLoad: (result: EncodeResult) => void
  onPlay: () => void
  onStop: () => void
  onVolumeChange: (v: number) => void
  eqLow: number
  eqMid: number
  eqHigh: number
}

const PRESETS = [
  { name: 'Aspirin',   smiles: 'CC(=O)Oc1ccccc1C(=O)O' },
  { name: 'Caffeine',  smiles: 'Cn1cnc2c1c(=O)n(c(=O)n2C)C' },
  { name: 'Morphine',  smiles: 'CN1CC[C@]23[C@@H]4[C@H]1CC5=C2C(=C(C=C5)O)O[C@H]3[C@H](O)C=C4' },
  { name: 'Ibuprofen', smiles: 'CC(C)Cc1ccc(cc1)C(C)C(=O)O' },
  { name: 'Dopamine',  smiles: 'NCCc1ccc(O)c(O)c1' },
]

export function Deck({
  label,
  state,
  onLoad,
  onPlay,
  onStop,
  onVolumeChange,
  eqLow,
  eqMid,
  eqHigh,
}: DeckProps) {
  const [inputSmiles, setInputSmiles] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  async function loadSmiles(smiles: string) {
    setLoading(true)
    setError(null)
    try {
      const result = await encode(smiles)
      onLoad(result)
      setInputSmiles('')
    } catch (e: any) {
      setError(e.message ?? 'Encode failed')
    } finally {
      setLoading(false)
    }
  }

  async function handlePreset(smiles: string) {
    await loadSmiles(smiles)
  }

  async function handleInputKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' && inputSmiles.trim()) {
      await loadSmiles(inputSmiles.trim())
    }
  }

  const accentColor = label === 'A' ? '#00ff88' : '#44aaff'

  return (
    <div
      className="flex flex-col gap-3 p-4 rounded-xl h-full"
      style={{ background: '#111111', border: '1px solid #222222' }}
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <span
          className="text-2xl font-bold tracking-widest"
          style={{ color: accentColor }}
        >
          DECK {label}
        </span>
        {state && (
          <span className="text-xs font-mono" style={{ color: '#555' }}>
            {state.result.key} · {state.result.beat_family}
          </span>
        )}
      </div>

      {/* Preset pills */}
      <div className="flex flex-wrap gap-1">
        {PRESETS.map((p) => (
          <button
            key={p.name}
            onClick={() => handlePreset(p.smiles)}
            disabled={loading}
            className="px-2 py-0.5 rounded-full text-xs font-mono transition-all duration-150 disabled:opacity-40"
            style={{
              background: '#1a1a1a',
              border: `1px solid ${accentColor}44`,
              color: accentColor,
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = accentColor + '22'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = '#1a1a1a'
            }}
          >
            {p.name}
          </button>
        ))}
      </div>

      {/* SMILES input */}
      <div className="flex flex-col gap-1">
        <input
          ref={inputRef}
          type="text"
          value={inputSmiles}
          onChange={(e) => {
            setInputSmiles(e.target.value)
            setError(null)
          }}
          onKeyDown={handleInputKeyDown}
          placeholder="Enter SMILES and press Enter..."
          disabled={loading}
          className="w-full px-3 py-2 text-xs font-mono rounded outline-none transition-all duration-150"
          style={{
            background: '#0d0d0d',
            border: error ? '1px solid #ff4444' : '1px solid #333',
            color: '#e0e0e0',
          }}
        />
        {error && (
          <span className="text-xs font-mono" style={{ color: '#ff4444' }}>
            {error}
          </span>
        )}
        {loading && (
          <span className="text-xs font-mono" style={{ color: '#888' }}>
            Encoding...
          </span>
        )}
      </div>

      {/* Molecule canvas */}
      <div className="flex justify-center">
        <MoleculeCanvas
          smiles={state?.result.smiles ?? ''}
          width={280}
          height={160}
        />
      </div>

      {/* Key + beat family + mode */}
      {state && (
        <div className="flex gap-2 justify-center flex-wrap">
          <span
            className="px-2 py-0.5 rounded text-xs font-mono"
            style={{ background: accentColor + '22', color: accentColor }}
          >
            Key: {state.result.key}
          </span>
          <span
            className="px-2 py-0.5 rounded text-xs font-mono"
            style={{ background: '#4488ff22', color: '#4488ff' }}
          >
            {state.result.beat_family}
          </span>
          {state.result.mode && (
            <span
              className="px-2 py-0.5 rounded text-xs font-mono"
              style={{ background: '#aa44ff22', color: '#aa44ff' }}
            >
              {state.result.mode}
            </span>
          )}
        </div>
      )}

      {/* Chemical channels LOW / MID / HIGH */}
      {state?.result.channels && (
        <div className="flex gap-2 justify-center">
          {([
            { label: 'LOW',  val: state.result.channels.low,  color: '#ff8844' },
            { label: 'MID',  val: state.result.channels.mid,  color: '#ffcc44' },
            { label: 'HIGH', val: state.result.channels.high, color: '#44aaff' },
          ] as const).map(({ label, val, color }) => (
            <div
              key={label}
              className="flex flex-col items-center px-2 py-1 rounded text-xs"
              style={{ background: '#1a1a1a', border: `1px solid ${color}44` }}
            >
              <span style={{ color: '#555' }}>{label}</span>
              <div className="w-10 h-1 rounded-full mt-1 mb-0.5" style={{ background: '#333' }}>
                <div
                  className="h-full rounded-full"
                  style={{ width: `${Math.min(1, val) * 100}%`, background: color }}
                />
              </div>
              <span className="font-mono" style={{ color }}>{val.toFixed(2)}</span>
            </div>
          ))}
        </div>
      )}

      {/* Descriptor bars */}
      {state && (
        <DescriptorBars
          descriptors_norm={state.result.descriptors_norm}
          descriptors_raw={state.result.descriptors_raw}
        />
      )}

      {/* EQ readout */}
      {state && (
        <div className="flex gap-2 justify-center">
          {[
            { label: 'LO', val: eqLow },
            { label: 'MID', val: eqMid },
            { label: 'HI', val: eqHigh },
          ].map(({ label: lbl, val }) => (
            <div
              key={lbl}
              className="flex flex-col items-center px-2 py-1 rounded text-xs"
              style={{ background: '#1a1a1a', border: '1px solid #222' }}
            >
              <span style={{ color: '#555' }}>{lbl}</span>
              <span className="font-mono" style={{ color: accentColor }}>
                {val.toFixed(2)}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Spacer */}
      <div className="flex-1" />

      {/* Play / Stop + Volume */}
      <div className="flex items-end gap-4 justify-between">
        <div className="flex gap-2">
          <button
            onClick={onPlay}
            disabled={!state || loading}
            className="px-4 py-2 rounded text-sm font-bold transition-all duration-150 disabled:opacity-30"
            style={{ background: '#00ff88', color: '#000' }}
            onMouseEnter={(e) => { e.currentTarget.style.background = '#00cc66' }}
            onMouseLeave={(e) => { e.currentTarget.style.background = '#00ff88' }}
          >
            PLAY
          </button>
          <button
            onClick={onStop}
            disabled={!state}
            className="px-4 py-2 rounded text-sm font-bold transition-all duration-150 disabled:opacity-30"
            style={{ background: '#ff4444', color: '#fff' }}
            onMouseEnter={(e) => { e.currentTarget.style.background = '#cc2222' }}
            onMouseLeave={(e) => { e.currentTarget.style.background = '#ff4444' }}
          >
            STOP
          </button>
        </div>

        {/* Volume fader */}
        <div className="flex flex-col items-center gap-1">
          <span className="text-xs" style={{ color: '#555' }}>VOL</span>
          <input
            type="range"
            min={0}
            max={1}
            step={0.01}
            value={state?.volume ?? 1}
            onChange={(e) => onVolumeChange(parseFloat(e.target.value))}
            className="v-slider"
            disabled={!state}
          />
          <span className="text-xs font-mono" style={{ color: accentColor }}>
            {((state?.volume ?? 1) * 100).toFixed(0)}%
          </span>
        </div>
      </div>

      {/* Playing indicator */}
      {state?.isPlaying && (
        <div className="flex items-center gap-2 justify-center">
          <div
            className="w-2 h-2 rounded-full animate-pulse"
            style={{ background: accentColor }}
          />
          <span className="text-xs font-mono" style={{ color: accentColor }}>
            PLAYING
          </span>
        </div>
      )}
    </div>
  )
}
