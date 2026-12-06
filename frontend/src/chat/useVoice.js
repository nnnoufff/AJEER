// Member 4 — voice for Ask AJEER, in the browser (no server).
// listen(): SpeechRecognition, lang ar-SA. speak(text): speechSynthesis with an Arabic voice when available.
// supported is false in browsers without SpeechRecognition (Firefox): the mic is hidden and typing still works.
// Privacy: in Chrome the audio is sent to Google to turn it into text.
import { useCallback, useEffect, useRef, useState } from 'react'

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null

export function useVoice() {
  const [listening, setListening] = useState(false)
  const rec = useRef(null)
  useEffect(() => () => { rec.current?.abort(); window.speechSynthesis?.cancel() }, [])

  const listen = useCallback((onText) => {
    if (!SR) return
    const r = new SR()
    r.lang = 'ar-SA'
    r.interimResults = true
    r.onresult = (e) => {
      const text = Array.from(e.results).map((x) => x[0].transcript).join(' ')
      onText(text, e.results[e.results.length - 1].isFinal)
    }
    r.onend = () => setListening(false)
    r.onerror = () => setListening(false)
    rec.current = r
    setListening(true)
    r.start()
  }, [])

  const stop = useCallback(() => rec.current?.stop(), [])

  const speak = useCallback((text) => {
    const s = window.speechSynthesis
    if (!s) return
    s.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = 'ar-SA'
    const v = s.getVoices().find((x) => x.lang?.startsWith('ar'))
    if (v) u.voice = v
    s.speak(u)
  }, [])

  return { supported: !!SR, canSpeak: typeof window !== 'undefined' && 'speechSynthesis' in window, listening, listen, stop, speak }
}
