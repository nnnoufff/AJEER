// Member 4 — shared motion hooks. All of them respect prefers-reduced-motion through theme.css or directly.
import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'

// Fades in every [data-reveal] element on the page once it scrolls into view.
// Pass deps when the page re-renders new [data-reveal] elements (e.g. after a filter).
export function useReveal(deps = []) {
  const { pathname } = useLocation()
  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((e) => {
          if (!e.isIntersecting) return
          e.target.classList.add('in')
          io.unobserve(e.target)
        }),
      { threshold: 0.12 },
    )
    document.querySelectorAll('[data-reveal]:not(.in)').forEach((el) => io.observe(el))
    return () => io.disconnect()
  }, [pathname, ...deps]) // eslint-disable-line react-hooks/exhaustive-deps
}

// True once the element has been on screen.
export function useInView(threshold = 0.3) {
  const ref = useRef(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return
      setSeen(true)
      io.disconnect()
    }, { threshold })
    io.observe(el)
    return () => io.disconnect()
  }, [threshold])
  return [ref, seen]
}

// Counts from 0 to target once run is true.
export function useCountUp(target, run, ms = 1100) {
  const [v, setV] = useState(0)
  useEffect(() => {
    if (!run) return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setV(target)
      return
    }
    let raf
    const t0 = performance.now()
    const tick = (t) => {
      const p = Math.min(1, (t - t0) / ms)
      setV(Math.round(target * (1 - Math.pow(1 - p, 3))))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, run, ms])
  return v
}
