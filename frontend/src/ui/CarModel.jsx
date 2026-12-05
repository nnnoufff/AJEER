// Member 4 — TEMPORARY: realistic 3D Lexus LX 700h in the hero, repainted sand, auto-rotating and draggable.
// Model from github.com/parsaBABALOO/Lexus-LX700h-Cinematic-3D-Experience. Its author states the model and the
// Lexus brand belong to Toyota Motor Corporation: demo use only, never commit or publish it.
// The .glb lives in frontend/public/models/ and is not committed.
import { useEffect, useRef } from 'react'
import '@google/model-viewer'

const SAND = [0.6, 0.44, 0.27, 1] // linear RGBA, a warm desert sand
const TAN_LEATHER = [0.32, 0.2, 0.11, 1]

export default function CarModel({ className }) {
  const ref = useRef(null)

  useEffect(() => {
    const mv = ref.current
    if (!mv) return
    const paint = () => {
      for (const m of mv.model?.materials ?? []) {
        const pbr = m.pbrMetallicRoughness
        if (m.name === 'LX700hCarPaint1') {
          pbr.setBaseColorFactor(SAND)
          pbr.setMetallicFactor(0.6)
          pbr.setRoughnessFactor(0.3)
        } else if (m.name === 'LX700hLeather_3') {
          pbr.setBaseColorFactor(TAN_LEATHER) // red seats -> tan leather
        }
      }
    }
    mv.addEventListener('load', paint)
    if (mv.loaded) paint()
    return () => mv.removeEventListener('load', paint)
  }, [])

  return (
    <model-viewer
      ref={ref}
      class={className}
      src="/models/lx700h.glb"
      alt="سيارة لكزز LX بلون رملي تلف 360 درجة"
      camera-controls=""
      disable-zoom=""
      disable-pan=""
      auto-rotate=""
      auto-rotate-delay="0"
      rotation-per-second="18deg"
      interaction-prompt="none"
      camera-orbit="40deg 78deg 82%"
      min-camera-orbit="auto 60deg auto"
      max-camera-orbit="auto 88deg auto"
      field-of-view="26deg"
      shadow-intensity="1"
      shadow-softness="0.9"
      environment-image="neutral"
      exposure="1.05"
      loading="eager"
    />
  )
}
