import { useEffect, useRef } from 'react'
import SmilesDrawer from 'smiles-drawer'

interface Props {
  smiles: string
  width?: number
  height?: number
}

export function MoleculeCanvas({ smiles, width = 300, height = 200 }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    if (!smiles || !canvasRef.current) return
    try {
      const drawer = new SmilesDrawer.Drawer({ width, height })
      SmilesDrawer.parse(
        smiles,
        (tree: any) => {
          drawer.draw(tree, canvasRef.current, 'dark')
        },
        (_err: any) => {}
      )
    } catch (_e) {}
  }, [smiles, width, height])

  return (
    <canvas
      ref={canvasRef}
      width={width}
      height={height}
      className="rounded"
      style={{ background: '#0d0d0d' }}
    />
  )
}
