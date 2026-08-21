import type { EncodeResult } from '../types'
import { MoleculeCanvas } from './MoleculeCanvas'
import { DescriptorBars } from './DescriptorBars'

interface Props {
  result: EncodeResult | null
  t: number
}

export function CrossfadeMolecule({ result, t }: Props) {
  if (!result) {
    return (
      <div
        className="flex items-center justify-center w-full p-4 rounded-xl"
        style={{ background: '#111111', border: '1px solid #222222', minHeight: '120px' }}
      >
        <span className="text-sm font-mono" style={{ color: '#333' }}>
          Load molecules on both decks to see crossfade interpolation
        </span>
      </div>
    )
  }

  return (
    <div
      className="flex gap-6 w-full p-4 rounded-xl items-start"
      style={{ background: '#111111', border: '1px solid #222222' }}
    >
      {/* Label + Canvas */}
      <div className="flex flex-col items-center gap-2 shrink-0">
        <div className="flex items-center gap-3">
          <span className="text-sm font-mono font-bold" style={{ color: '#ff88cc' }}>
            CROSSFADE
          </span>
          <span
            className="px-2 py-0.5 rounded text-xs font-mono"
            style={{ background: '#ff88cc22', color: '#ff88cc' }}
          >
            t = {t.toFixed(2)}
          </span>
        </div>
        <MoleculeCanvas smiles={result.smiles} width={400} height={220} />
        <div className="flex gap-2">
          <span
            className="px-2 py-0.5 rounded text-xs font-mono"
            style={{ background: '#ff88cc22', color: '#ff88cc' }}
          >
            Key: {result.key}
          </span>
          <span
            className="px-2 py-0.5 rounded text-xs font-mono"
            style={{ background: '#88aaff22', color: '#88aaff' }}
          >
            {result.beat_family}
          </span>
        </div>
      </div>

      {/* SMILES + descriptors */}
      <div className="flex flex-col gap-3 flex-1 min-w-0">
        <div>
          <div className="text-xs font-mono mb-1" style={{ color: '#555' }}>
            SMILES
          </div>
          <div
            className="text-xs font-mono break-all p-2 rounded"
            style={{
              background: '#0d0d0d',
              border: '1px solid #222',
              color: '#aaa',
            }}
          >
            {result.smiles}
          </div>
        </div>
        <div>
          <div className="text-xs font-mono mb-1" style={{ color: '#555' }}>
            SELFIES
          </div>
          <div
            className="text-xs font-mono break-all p-2 rounded"
            style={{
              background: '#0d0d0d',
              border: '1px solid #222',
              color: '#666',
            }}
          >
            {result.selfies}
          </div>
        </div>
        <DescriptorBars
          descriptors_norm={result.descriptors_norm}
          descriptors_raw={result.descriptors_raw}
        />
      </div>
    </div>
  )
}
