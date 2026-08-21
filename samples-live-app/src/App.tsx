import { useState, useEffect, useRef, useCallback } from 'react'
import * as Tone from 'tone'
import type { DeckState, EncodeResult, MidiMapping } from './types'
import { health, mix, crossfade, mixCrossfade } from './api'
import { Deck } from './components/Deck'
import { Mixer } from './components/Mixer'
import { CrossfadeMolecule } from './components/CrossfadeMolecule'
import { MidiLearn } from './components/MidiLearn'

export default function App() {
  const [deckA, setDeckA] = useState<DeckState | null>(null)
  const [deckB, setDeckB] = useState<DeckState | null>(null)
  const [crossfadeT, setCrossfadeT] = useState(0.5)
  const [crossfadeMol, setCrossfadeMol] = useState<EncodeResult | null>(null)
  const [eqLow, setEqLow] = useState(1.0)
  const [eqMid, setEqMid] = useState(1.0)
  const [eqHigh, setEqHigh] = useState(1.0)
  const [backendReady, setBackendReady] = useState(false)
  const [backendStatus, setBackendStatus] = useState<string>('Connecting...')
  const [showMidi, setShowMidi] = useState(false)
  const midiMappingRef = useRef<MidiMapping>({})

  const playerARef = useRef<Tone.Player | null>(null)
  const playerBRef = useRef<Tone.Player | null>(null)

  // Live refs for MIDI CC handlers (avoid stale closures)
  const crossfadeTRef  = useRef(crossfadeT)
  const eqLowRef       = useRef(eqLow)
  const eqMidRef       = useRef(eqMid)
  const eqHighRef      = useRef(eqHigh)
  crossfadeTRef.current = crossfadeT
  eqLowRef.current      = eqLow
  eqMidRef.current      = eqMid
  eqHighRef.current     = eqHigh

  // Poll /health until ready
  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>

    async function checkHealth() {
      try {
        const h = await health()
        if (active) {
          if (h.status === 'ok') {
            setBackendReady(true)
            setBackendStatus(
              `Connected — ${h.drugbank_size} molecules, ${h.token_map_size} tokens`
            )
          } else {
            setBackendStatus(`Backend status: ${h.status}`)
            timer = setTimeout(checkHealth, 2000)
          }
        }
      } catch {
        if (active) {
          setBackendStatus('Backend offline — retrying...')
          timer = setTimeout(checkHealth, 2000)
        }
      }
    }

    checkHealth()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [])

  // Apply crossfade volume blend whenever t or players change
  useEffect(() => {
    if (playerARef.current) {
      try {
        playerARef.current.volume.value = Tone.gainToDb(Math.max(0.001, 1 - crossfadeT))
      } catch { /* player may be disposed */ }
    }
    if (playerBRef.current) {
      try {
        playerBRef.current.volume.value = Tone.gainToDb(Math.max(0.001, crossfadeT))
      } catch { /* player may be disposed */ }
    }
  }, [crossfadeT])

  // Wire MIDI CC → controls
  const handleMidiMapping = useCallback((mapping: MidiMapping) => {
    midiMappingRef.current = mapping
  }, [])

  useEffect(() => {
    if (!navigator.requestMIDIAccess) return
    navigator.requestMIDIAccess().then((access) => {
      function onMessage(e: MIDIMessageEvent) {
        if (!e.data) return
        const [status, cc, value] = Array.from(e.data)
        if ((status & 0xf0) !== 0xb0) return
        const m = midiMappingRef.current
        const norm = value / 127

        if (cc === m.crossfader) setCrossfadeT(norm)
        else if (cc === m.eqLow)  setEqLow(norm * 2)
        else if (cc === m.eqMid)  setEqMid(norm * 2)
        else if (cc === m.eqHigh) setEqHigh(norm * 2)
        else if (cc === m.volumeA) {
          setDeckA((prev) => prev ? { ...prev, volume: norm } : prev)
          if (playerARef.current) {
            try { playerARef.current.volume.value = Tone.gainToDb(Math.max(0.001, norm * (1 - crossfadeTRef.current))) } catch {}
          }
        } else if (cc === m.volumeB) {
          setDeckB((prev) => prev ? { ...prev, volume: norm } : prev)
          if (playerBRef.current) {
            try { playerBRef.current.volume.value = Tone.gainToDb(Math.max(0.001, norm * crossfadeTRef.current)) } catch {}
          }
        }
      }
      Array.from(access.inputs.values()).forEach((input) => {
        input.onmidimessage = onMessage
      })
      access.onstatechange = () => {
        Array.from(access.inputs.values()).forEach((input) => {
          input.onmidimessage = onMessage
        })
      }
    }).catch(() => {})
  }, [])

  // Crossfade molecule — fetch when both decks loaded and t changes
  const crossfadeTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const fetchCrossfade = useCallback(
    async (smilesA: string, smilesB: string, t: number) => {
      try {
        const result = await crossfade(smilesA, smilesB, t)
        setCrossfadeMol(result)
      } catch { /* silent */ }
    },
    []
  )

  useEffect(() => {
    if (!deckA?.result || !deckB?.result) return
    if (crossfadeTimer.current) clearTimeout(crossfadeTimer.current)
    crossfadeTimer.current = setTimeout(() => {
      fetchCrossfade(deckA.result.smiles, deckB.result.smiles, crossfadeT)
    }, 300)
  }, [deckA?.result?.smiles, deckB?.result?.smiles, crossfadeT, fetchCrossfade])

  // Load deck
  function handleLoadA(result: EncodeResult) {
    setDeckA({ result, isPlaying: false, volume: 1 })
  }
  function handleLoadB(result: EncodeResult) {
    setDeckB({ result, isPlaying: false, volume: 1 })
  }

  // Play deck — uses /mix_crossfade when both decks loaded, /mix otherwise
  async function playDeck(deck: 'A' | 'B') {
    const state = deck === 'A' ? deckA : deckB
    if (!state) return

    try {
      let wavUrl: string
      if (deckA?.result && deckB?.result) {
        const res = await mixCrossfade(
          deckA.result.smiles, deckB.result.smiles,
          deck === 'A' ? 0.0 : 1.0,
          eqLow, eqMid, eqHigh
        )
        wavUrl = res.wav
      } else {
        const res = await mix(state.result.smiles, eqLow, eqMid, eqHigh)
        wavUrl = res.wav
      }

      const ref = deck === 'A' ? playerARef : playerBRef
      if (ref.current) {
        try { ref.current.stop() } catch { /* ignore */ }
        ref.current.dispose()
        ref.current = null
      }

      await Tone.start()

      const player = new Tone.Player({
        url: wavUrl,
        loop: true,
      }).toDestination()

      player.volume.value = Tone.gainToDb(
        Math.max(0.001, deck === 'A' ? 1 - crossfadeT : crossfadeT)
      )

      ref.current = player
      await Tone.loaded()
      player.start()

      if (deck === 'A') {
        setDeckA((prev) => prev ? { ...prev, isPlaying: true } : prev)
      } else {
        setDeckB((prev) => prev ? { ...prev, isPlaying: true } : prev)
      }
    } catch (e: any) {
      console.error('Play error:', e)
    }
  }

  // Stop deck
  function stopDeck(deck: 'A' | 'B') {
    const ref = deck === 'A' ? playerARef : playerBRef
    if (ref.current) {
      try { ref.current.stop() } catch { /* ignore */ }
      ref.current.dispose()
      ref.current = null
    }
    if (deck === 'A') {
      setDeckA((prev) => prev ? { ...prev, isPlaying: false } : prev)
    } else {
      setDeckB((prev) => prev ? { ...prev, isPlaying: false } : prev)
    }
  }

  // Volume change
  function handleVolumeA(v: number) {
    setDeckA((prev) => prev ? { ...prev, volume: v } : prev)
    if (playerARef.current) {
      try {
        playerARef.current.volume.value = Tone.gainToDb(Math.max(0.001, v * (1 - crossfadeT)))
      } catch { /* ignore */ }
    }
  }
  function handleVolumeB(v: number) {
    setDeckB((prev) => prev ? { ...prev, volume: v } : prev)
    if (playerBRef.current) {
      try {
        playerBRef.current.volume.value = Tone.gainToDb(Math.max(0.001, v * crossfadeT))
      } catch { /* ignore */ }
    }
  }

  // Loading screen
  if (!backendReady) {
    return (
      <div
        className="flex flex-col items-center justify-center w-screen h-screen"
        style={{ background: '#0a0a0a' }}
      >
        <div className="flex flex-col items-center gap-4">
          <div className="text-4xl font-bold tracking-widest" style={{ color: '#00ff88' }}>
            SAMPLES-Live
          </div>
          <div className="text-sm font-mono" style={{ color: '#555' }}>
            molecules as music
          </div>
          <div className="mt-6">
            <div
              className="w-8 h-8 rounded-full border-2 border-t-transparent animate-spin"
              style={{ borderColor: '#00ff88 transparent transparent transparent' }}
            />
          </div>
          <div className="text-sm font-mono" style={{ color: '#888' }}>
            {backendStatus}
          </div>
          <div className="text-xs font-mono mt-2" style={{ color: '#333' }}>
            Start the backend: <span style={{ color: '#555' }}>python api.py</span>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div
      className="flex flex-col w-screen h-screen overflow-hidden p-3 gap-3"
      style={{ background: '#0a0a0a' }}
    >
      {/* Top bar */}
      <div className="flex items-center justify-between px-2">
        <div className="text-lg font-bold tracking-widest" style={{ color: '#00ff88' }}>
          SAMPLES-Live
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowMidi((v) => !v)}
            className="px-2 py-0.5 rounded text-xs font-mono transition-all duration-150"
            style={{
              background: showMidi ? '#00ff8822' : '#1a1a1a',
              border: '1px solid #00ff8844',
              color: '#00ff88',
            }}
          >
            MIDI
          </button>
          <div className="text-xs font-mono" style={{ color: '#333' }}>
            {backendStatus}
          </div>
        </div>
      </div>

      {/* MIDI learn panel (collapsible) */}
      {showMidi && (
        <div className="shrink-0">
          <MidiLearn onMapping={handleMidiMapping} />
        </div>
      )}

      {/* Three-column layout: Deck A | Mixer | Deck B */}
      <div className="flex gap-3 flex-1 min-h-0">
        {/* Deck A */}
        <div className="flex-1 min-w-0 overflow-y-auto">
          <Deck
            label="A"
            state={deckA}
            onLoad={handleLoadA}
            onPlay={() => playDeck('A')}
            onStop={() => stopDeck('A')}
            onVolumeChange={handleVolumeA}
            eqLow={eqLow}
            eqMid={eqMid}
            eqHigh={eqHigh}
          />
        </div>

        {/* Mixer */}
        <div className="w-48 shrink-0">
          <Mixer
            crossfadeT={crossfadeT}
            onCrossfadeChange={setCrossfadeT}
            eqLow={eqLow}
            eqMid={eqMid}
            eqHigh={eqHigh}
            onEqLowChange={setEqLow}
            onEqMidChange={setEqMid}
            onEqHighChange={setEqHigh}
          />
        </div>

        {/* Deck B */}
        <div className="flex-1 min-w-0 overflow-y-auto">
          <Deck
            label="B"
            state={deckB}
            onLoad={handleLoadB}
            onPlay={() => playDeck('B')}
            onStop={() => stopDeck('B')}
            onVolumeChange={handleVolumeB}
            eqLow={eqLow}
            eqMid={eqMid}
            eqHigh={eqHigh}
          />
        </div>
      </div>

      {/* CrossfadeMolecule panel */}
      <div className="shrink-0">
        <CrossfadeMolecule result={crossfadeMol} t={crossfadeT} />
      </div>
    </div>
  )
}
