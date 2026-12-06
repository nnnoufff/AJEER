// Member 1 — guided 8-view capture, the same views at pickup and return.
// "صوّر" opens the phone camera; "صورة تجريبية" fills the view for the demo.
// Later: ask for a retake when a photo is blurry, dark or the car is not in the frame.
import { useRef, useState } from 'react'
import { Icon } from '../ui/index.js'
import { img, VIEWS } from '../demo/data.js'
import Blueprint from './Blueprint.jsx'

export default function CaptureFlow({ car, onFinish }) {
  const [shots, setShots] = useState({})
  const [i, setI] = useState(0)
  const file = useRef(null)
  const v = VIEWS[i]
  const count = Object.keys(shots).length
  const done = count === VIEWS.length

  const take = (src) => {
    const next = { ...shots, [v.id]: { src, at: new Date() } }
    setShots(next)
    const nextIdx = VIEWS.findIndex((x) => !next[x.id])
    if (nextIdx >= 0) setI(nextIdx)
  }

  return (
    <div className="aj-cap">
      <div className="aj-cap-head">
        <p className="aj-h4">{done ? 'اكتملت الصور' : `صوّر: ${v.label}`}</p>
        <span className="aj-muted">{count} / 8</span>
      </div>
      <div className="aj-cap-bar" aria-hidden="true">{VIEWS.map((x) => <i key={x.id} className={shots[x.id] ? 'on' : x.id === v.id ? 'now' : ''} />)}</div>

      <div className="aj-cap-frame">
        {shots[v.id] ? (
          <>
            <img src={shots[v.id].src} alt={`صورة ${v.label}`} />
            <span className="aj-cap-lock">{Icon.lock} مقفلة · {shots[v.id].at.toLocaleTimeString('ar-SA-u-nu-latn', { hour: 'numeric', minute: '2-digit' })}</span>
          </>
        ) : (
          <div className="aj-cap-guide">
            <Blueprint view={v.id} label={`قف عند ${v.label} من السيارة`} />
            <p>قف عند <b>{v.label}</b> وخلّ السيارة كاملة في الصورة</p>
          </div>
        )}
      </div>

      {!done ? (
        <div className="aj-cap-actions">
          <button type="button" className="aj-btn aj-btn-ink" onClick={() => file.current?.click()}>{Icon.camera} صوّر</button>
          <button type="button" className="aj-btn aj-btn-ghost" onClick={() => take(img(car.photo, 900))}>صورة تجريبية</button>
          <input ref={file} type="file" accept="image/*" capture="environment" hidden
            onChange={(e) => { const f = e.target.files?.[0]; if (f) take(URL.createObjectURL(f)); e.target.value = '' }} />
        </div>
      ) : (
        <button type="button" className="aj-btn aj-btn-ink aj-btn-block" onClick={() => onFinish(shots)}>متابعة</button>
      )}

      <div className="aj-cap-thumbs" role="group" aria-label="الزوايا">
        {VIEWS.map((x, n) => (
          <button key={x.id} type="button" className={`${n === i ? 'on' : ''} ${shots[x.id] ? 'has' : ''}`} onClick={() => setI(n)} aria-label={`${x.label}${shots[x.id] ? ' — تم' : ''}`}>
            {shots[x.id] ? <img src={shots[x.id].src} alt="" /> : <span>{n + 1}</span>}
            <small>{x.label}</small>
          </button>
        ))}
      </div>
      <p className="aj-muted aj-small aj-center">{Icon.lock} كل صورة تنقفل بوقتها وموقعها وما تنعدّل</p>
    </div>
  )
}
