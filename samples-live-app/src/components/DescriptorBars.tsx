interface Props {
  descriptors_norm: Record<string, number>
  descriptors_raw?: Record<string, number>
}

const DESCRIPTORS = [
  { key: 'mw',   label: 'MW',   color: '#888888', category: 'size' },
  { key: 'logp', label: 'LogP', color: '#ff8844', category: 'lipo' },
  { key: 'hbd',  label: 'HBD',  color: '#4488ff', category: 'polar' },
  { key: 'hba',  label: 'HBA',  color: '#4488ff', category: 'polar' },
  { key: 'tpsa', label: 'TPSA', color: '#4488ff', category: 'polar' },
  { key: 'rotb', label: 'RotB', color: '#888888', category: 'size' },
  { key: 'fsp3', label: 'Fsp3', color: '#ff8844', category: 'lipo' },
  { key: 'arom', label: 'Arom', color: '#888888', category: 'size' },
  { key: 'qed',  label: 'QED',  color: '#00ff88', category: 'qed' },
]

export function DescriptorBars({ descriptors_norm, descriptors_raw }: Props) {
  return (
    <div className="flex flex-col gap-1 w-full">
      {DESCRIPTORS.map(({ key, label, color }) => {
        const norm = descriptors_norm?.[key] ?? 0
        const raw = descriptors_raw?.[key]
        const pct = Math.min(100, Math.max(0, norm * 100))

        return (
          <div key={key} className="flex items-center gap-2">
            <span
              className="text-xs w-8 text-right shrink-0"
              style={{ color: '#888888' }}
            >
              {label}
            </span>
            <div className="flex-1 h-2 rounded-full" style={{ background: '#222' }}>
              <div
                className="h-2 rounded-full transition-all duration-300"
                style={{ width: `${pct}%`, background: color }}
              />
            </div>
            <span className="text-xs w-10 text-right shrink-0 font-mono" style={{ color }}>
              {raw !== undefined ? raw.toFixed(1) : norm.toFixed(2)}
            </span>
          </div>
        )
      })}
    </div>
  )
}
