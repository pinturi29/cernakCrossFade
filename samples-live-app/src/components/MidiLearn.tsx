import { useState, useEffect, useRef, useCallback } from 'react'
import type { MidiMapping } from '../types'

const STORAGE_KEY = 'z1_mapping'
const CONTROLS = ['crossfader', 'eqLow', 'eqMid', 'eqHigh', 'volumeA', 'volumeB'] as const
type ControlKey = typeof CONTROLS[number]

const CONTROL_LABELS: Record<ControlKey, string> = {
  crossfader: 'Crossfader',
  eqLow:      'EQ Low',
  eqMid:      'EQ Mid',
  eqHigh:     'EQ High',
  volumeA:    'Vol A',
  volumeB:    'Vol B',
}

interface Props {
  onMapping: (mapping: MidiMapping) => void
}

export function MidiLearn({ onMapping }: Props) {
  const [mapping, setMapping] = useState<MidiMapping>(() => {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}')
    } catch {
      return {}
    }
  })
  const [learning, setLearning] = useState<ControlKey | null>(null)
  const [midiReady, setMidiReady] = useState(false)
  const [deviceName, setDeviceName] = useState<string>('No MIDI device')
  const accessRef = useRef<MIDIAccess | null>(null)

  useEffect(() => {
    onMapping(mapping)
  }, [mapping, onMapping])

  useEffect(() => {
    if (!navigator.requestMIDIAccess) return
    navigator.requestMIDIAccess().then((access) => {
      accessRef.current = access
      setMidiReady(true)

      const inputs = Array.from(access.inputs.values())
      if (inputs.length > 0) setDeviceName(inputs[0].name ?? 'MIDI device')

      access.onstatechange = () => {
        const ins = Array.from(access.inputs.values())
        setDeviceName(ins[0]?.name ?? 'No MIDI device')
      }
    }).catch(() => {})
  }, [])

  const learnTarget = useRef<ControlKey | null>(null)
  learnTarget.current = learning

  const handleMidiMessage = useCallback((e: MIDIMessageEvent) => {
    if (!e.data) return
    const [status, cc] = Array.from(e.data)
    const isCC = (status & 0xf0) === 0xb0
    if (!isCC || learnTarget.current === null) return

    const target = learnTarget.current
    setMapping((prev) => {
      const next = { ...prev, [target]: cc }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      return next
    })
    setLearning(null)
  }, [])

  useEffect(() => {
    if (!midiReady || !accessRef.current) return
    const inputs = Array.from(accessRef.current.inputs.values())
    inputs.forEach((input) => { input.onmidimessage = handleMidiMessage })
    return () => {
      inputs.forEach((input) => { input.onmidimessage = null })
    }
  }, [midiReady, handleMidiMessage])

  function clearMapping(key: ControlKey) {
    setMapping((prev) => {
      const next = { ...prev }
      delete next[key]
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      return next
    })
  }

  return (
    <div
      className="flex flex-col gap-3 p-3 rounded-xl"
      style={{ background: '#111111', border: '1px solid #222222' }}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-mono font-bold tracking-widest" style={{ color: '#00ff88' }}>
          MIDI LEARN
        </span>
        <span className="text-xs font-mono" style={{ color: midiReady ? '#00ff88' : '#555' }}>
          {midiReady ? deviceName : 'Web MIDI unavailable'}
        </span>
      </div>

      <div className="grid grid-cols-3 gap-2">
        {CONTROLS.map((key) => {
          const isLearning = learning === key
          const cc = mapping[key]
          return (
            <div
              key={key}
              className="flex flex-col items-center gap-1 p-2 rounded"
              style={{ background: '#0d0d0d', border: `1px solid ${isLearning ? '#00ff88' : '#222'}` }}
            >
              <span className="text-xs font-mono" style={{ color: '#888' }}>
                {CONTROL_LABELS[key]}
              </span>
              <span className="text-xs font-mono" style={{ color: cc !== undefined ? '#00ff88' : '#333' }}>
                {cc !== undefined ? `CC${cc}` : '—'}
              </span>
              <div className="flex gap-1">
                <button
                  onClick={() => setLearning(isLearning ? null : key)}
                  disabled={!midiReady}
                  className="px-2 py-0.5 rounded text-xs font-mono transition-all duration-150 disabled:opacity-30"
                  style={{
                    background: isLearning ? '#00ff88' : '#1a1a1a',
                    color: isLearning ? '#000' : '#00ff88',
                    border: '1px solid #00ff8844',
                  }}
                >
                  {isLearning ? 'MOVE' : 'LEARN'}
                </button>
                {cc !== undefined && (
                  <button
                    onClick={() => clearMapping(key)}
                    className="px-1.5 py-0.5 rounded text-xs font-mono"
                    style={{ background: '#1a1a1a', color: '#ff4444', border: '1px solid #ff444422' }}
                  >
                    ×
                  </button>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
