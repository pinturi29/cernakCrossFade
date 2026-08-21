import { useCallback, useRef } from 'react'

interface MixerProps {
  crossfadeT: number
  onCrossfadeChange: (t: number) => void
  eqLow: number
  eqMid: number
  eqHigh: number
  onEqLowChange: (v: number) => void
  onEqMidChange: (v: number) => void
  onEqHighChange: (v: number) => void
}

export function Mixer({
  crossfadeT,
  onCrossfadeChange,
  eqLow,
  eqMid,
  eqHigh,
  onEqLowChange,
  onEqMidChange,
  onEqHighChange,
}: MixerProps) {
  const debounceTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const handleCrossfadeChange = useCallback(
    (val: number) => {
      if (debounceTimer.current) clearTimeout(debounceTimer.current)
      debounceTimer.current = setTimeout(() => {
        onCrossfadeChange(val)
      }, 200)
    },
    [onCrossfadeChange]
  )

  const eqSliders = [
    { label: 'LOW',  value: eqLow,  onChange: onEqLowChange,  color: '#ff8844' },
    { label: 'MID',  value: eqMid,  onChange: onEqMidChange,  color: '#ffcc44' },
    { label: 'HIGH', value: eqHigh, onChange: onEqHighChange, color: '#44aaff' },
  ]

  return (
    <div
      className="flex flex-col items-center gap-6 p-4 rounded-xl h-full"
      style={{ background: '#111111', border: '1px solid #222222' }}
    >
      {/* Header */}
      <span className="text-lg font-bold tracking-widest" style={{ color: '#00ff88' }}>
        MIXER
      </span>

      {/* BPM display */}
      <div
        className="px-4 py-2 rounded text-center"
        style={{ background: '#0d0d0d', border: '1px solid #222' }}
      >
        <div className="text-2xl font-mono font-bold" style={{ color: '#00ff88' }}>
          124
        </div>
        <div className="text-xs font-mono" style={{ color: '#555' }}>
          BPM
        </div>
      </div>

      {/* EQ sliders */}
      <div className="flex flex-col gap-2 w-full">
        <span className="text-xs font-mono text-center" style={{ color: '#555' }}>
          EQ
        </span>
        <div className="flex justify-around items-end gap-3">
          {eqSliders.map(({ label, value, onChange, color }) => (
            <div key={label} className="flex flex-col items-center gap-1">
              <span className="text-xs font-mono" style={{ color }}>
                {value.toFixed(2)}
              </span>
              <input
                type="range"
                min={0}
                max={2}
                step={0.01}
                value={value}
                onChange={(e) => onChange(parseFloat(e.target.value))}
                className="v-slider"
                style={{ accentColor: color }}
              />
              <span className="text-xs font-mono" style={{ color: '#555' }}>
                {label}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Spacer */}
      <div className="flex-1" />

      {/* Crossfader */}
      <div className="flex flex-col items-center gap-2 w-full">
        <div className="flex justify-between w-full px-1">
          <span className="text-xs font-mono" style={{ color: '#00ff88' }}>A</span>
          <span
            className="text-xs font-mono"
            style={{ color: '#888' }}
          >
            CROSSFADE
          </span>
          <span className="text-xs font-mono" style={{ color: '#44aaff' }}>B</span>
        </div>
        <input
          type="range"
          min={0}
          max={1}
          step={0.01}
          defaultValue={crossfadeT}
          onChange={(e) => handleCrossfadeChange(parseFloat(e.target.value))}
          className="h-slider w-full"
        />
        <span className="text-xs font-mono" style={{ color: '#555' }}>
          t = {crossfadeT.toFixed(2)}
        </span>
      </div>

      {/* Crossfade blend visual */}
      <div
        className="w-full h-2 rounded-full overflow-hidden"
        style={{ background: '#1a1a1a' }}
      >
        <div
          className="h-full rounded-full transition-all duration-300"
          style={{
            background: `linear-gradient(to right, #00ff88 ${(1 - crossfadeT) * 100}%, #44aaff ${(1 - crossfadeT) * 100}%)`,
            width: '100%',
          }}
        />
      </div>
    </div>
  )
}
