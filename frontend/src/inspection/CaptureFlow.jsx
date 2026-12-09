// Member 1 — guided 8-view capture, shared by pickup and return.
// Camera only: the input asks for the rear camera (capture="environment"); phones open the camera, not the gallery.
// Every photo is locked by the gateway (sha256, write-once), so a stored photo cannot be retaken.
import { useRef, useState } from 'react'
import { inspectPhoto, uploadPhoto } from '../api/gateway.js'
import { Icon } from '../ui/index.js'
import Blueprint from './Blueprint.jsx'
import PhotoOverlay from './PhotoOverlay.jsx'
import { getDeviceId } from './device.js'
import { CAPTURE_ORDER, SEVERITY_LABEL, TYPE_LABEL, VIEW_GUIDE, VIEW_LABEL, partLabel, pct } from './labels.js'

// File names (Arabic, like the photo set) -> view, so one selection of 8 files fills the 8 views.
const NAME_VIEW = {
  'امام': 'front', 'امام يسار': 'front_left', 'يسار': 'left', 'خلف يسار': 'rear_left',
  'خلف': 'rear', 'خلف يمين': 'rear_right', 'يمين': 'right', 'امام يمين': 'front_right',
}
const normName = (file) => file.name.replace(/\.[^.]+$/, '').normalize('NFC').replace(/[أإآ]/g, 'ا').replace(/(^|\s)ال/g, '$1').replace(/\s+/g, ' ').trim()
// Several files at once is for a computer (files on disk); a phone keeps the camera-only input.
const canBulk = () => typeof window !== 'undefined' && !window.matchMedia?.('(pointer: coarse)').matches

const STATE_TEXT = { uploading: 'جاري رفع الصورة وقفلها…', inspecting: 'جاري فحص الصورة…' }

// shots: { [view]: { state: 'uploading' | 'inspecting' | 'done' | 'error', url, file, photo, damages, error, inspectError } }
export default function CaptureFlow({ rentalId, stage, shots, setShot, geo, inspectEach = false, locked = false }) {
  const [idx, setIdx] = useState(() => Math.max(0, CAPTURE_ORDER.findIndex((v) => !shots[v])))
  const input = useRef(null)
  const many = useRef(null)
  const view = CAPTURE_ORDER[idx]
  const shot = shots[view]
  const doneCount = CAPTURE_ORDER.filter((v) => shots[v]?.state === 'done').length
  const busy = shot && (shot.state === 'uploading' || shot.state === 'inspecting')
  const canShoot = !locked && !busy && (!shot || shot.state === 'error')

  // The gateway inspects the photo it locked (hash checked), so the result is about the stored photo.
  async function runInspect(v) {
    setShot(v, { state: 'inspecting', inspectError: false })
    try {
      const res = await inspectPhoto(rentalId, stage, v)
      setShot(v, { state: 'done', damages: res.damages ?? [] })
    } catch {
      setShot(v, { state: 'done', damages: [], inspectError: true })
    }
  }

  // Uploads (and inspects) one file for one view; true when the photo is stored.
  async function shoot(v, file, inspect = inspectEach) {
    if (shots[v]?.url) URL.revokeObjectURL(shots[v].url)
    setShot(v, { state: 'uploading', url: URL.createObjectURL(file), file, error: null, damages: [] })
    try {
      const photo = await uploadPhoto(rentalId, {
        stage, view: v, takenAt: new Date().toISOString(), lat: geo.lat, lng: geo.lng, deviceId: getDeviceId(), file,
      })
      setShot(v, { photo, state: inspect ? 'inspecting' : 'done' })
    } catch {
      setShot(v, { state: 'error', error: 'تعذّر رفع الصورة. تأكد من الاتصال وصوّر مرة ثانية.' })
      return false
    }
    if (inspect) await runInspect(v)
    return true
  }

  async function onFile(e) {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (!(await shoot(view, file))) return
    const next = CAPTURE_ORDER.findIndex((x, i) => i !== idx && !shots[x])
    if (next >= 0) setIdx(next)
  }

  // Demo helper: the views not shot yet get the demo photos (a clean car, with the old rear dent on the rear right),
  // so a presenter shoots only the photo the story is about. Same upload and lock as any photo.
  async function fillRest() {
    const free = CAPTURE_ORDER.filter((v) => !shots[v] || shots[v].state === 'error')
    const queue = [...free]
    await Promise.all(Array.from({ length: 8 }, async () => {
      while (queue.length) {
        const v = queue.shift()
        const name = v === 'rear_right' ? 'rear_right_dent' : v
        try {
          const blob = await (await fetch(`${import.meta.env.BASE_URL}demo-photos/${name}.jpg`)).blob()
          // The clean demo photos are known: no per-photo inspection (the slow part). The old dent is inspected, so it is recorded.
          await shoot(v, new File([blob], `${name}.jpg`, { type: 'image/jpeg' }), v === 'rear_right' ? inspectEach : false)
        } catch { setShot(v, { state: 'error', error: 'تعذّر تحميل صورة العرض.' }) }
      }
    }))
  }

  // Many files at once: each goes to the view its name says (أمام يمين.jpg ...), the others fill the free views in order.
  // Three uploads at a time, so a slow connection is not flooded.
  async function onFiles(e) {
    const files = [...(e.target.files ?? [])]
    e.target.value = ''
    if (!files.length) return
    const taken = new Set(CAPTURE_ORDER.filter((v) => shots[v]?.state === 'done'))
    const jobs = []
    const rest = []
    for (const f of files.sort((a, b) => a.name.localeCompare(b.name, 'ar'))) {
      const v = NAME_VIEW[normName(f)]
      if (v && !taken.has(v)) { taken.add(v); jobs.push([v, f]) } else rest.push(f)
    }
    for (const f of rest) {
      const v = CAPTURE_ORDER.find((x) => !taken.has(x))
      if (!v) break
      taken.add(v)
      jobs.push([v, f])
    }
    const queue = [...jobs]
    await Promise.all(Array.from({ length: 3 }, async () => {
      while (queue.length) { const [v, f] = queue.shift(); await shoot(v, f) }
    }))
  }

  const views = Object.fromEntries(CAPTURE_ORDER.map((v) => [v, shots[v]?.state === 'done' ? 'done' : shots[v]?.state === 'error' ? 'error' : undefined]))
  const damages = shot?.damages ?? []

  return (
    <section className="ins-cap aj-wrap" aria-label="تصوير السيارة">
      <div className="ins-panel">
        <div className="ins-progress" aria-live="polite">
          <span><strong>{doneCount}</strong> من 8 صور</span>
          <div className="ins-bar" role="progressbar" aria-valuemin={0} aria-valuemax={8} aria-valuenow={doneCount}><i style={{ width: `${(doneCount / 8) * 100}%` }} /></div>
        </div>
        <Blueprint views={views} current={view} onView={(v) => setIdx(CAPTURE_ORDER.indexOf(v))} label="اختر الزاوية من المخطط" />
        <div className="ins-chips" role="group" aria-label="الزوايا">
          {CAPTURE_ORDER.map((v, i) => (
            <button key={v} type="button" className={`${i === idx ? 'on' : ''} ${views[v] ?? ''}`} aria-pressed={i === idx} onClick={() => setIdx(i)}>
              {views[v] === 'done' && Icon.check} {VIEW_LABEL[v]}
            </button>
          ))}
        </div>
      </div>

      <div className="ins-side">
        <p className="aj-eyebrow">الزاوية {idx + 1} من 8</p>
        <h2 className="aj-h3">{VIEW_LABEL[view]}</h2>
        <p className="aj-muted ins-guide">{VIEW_GUIDE[view]}</p>

        {shot?.url ? (
          <PhotoOverlay
            src={shot.url}
            alt={`صورة ${VIEW_LABEL[view]}`}
            tag={shot.photo ? <>{Icon.lock} مقفلة</> : null}
            boxes={damages.map((d) => ({ id: d.damage_id, bbox: d.bbox, tone: 'old', label: `${TYPE_LABEL[d.type]} — ${partLabel(d.part)}` }))}
          />
        ) : (
          <div className="ins-frame" aria-hidden="true"><span className="ins-frame-i">{Icon.camera}</span><span>{VIEW_LABEL[view]}</span></div>
        )}

        <div className="ins-status" aria-live="polite">
          {busy && <p className="aj-muted"><span className="ins-spin" /> {STATE_TEXT[shot.state]}</p>}
          {shot?.error && <p className="ins-err" role="alert">{shot.error}</p>}
          {shot?.state === 'done' && inspectEach && !shot.inspectError && (
            <p className="aj-muted">{damages.length ? `${damages.length} ${damages.length === 1 ? 'ضرر سابق' : 'أضرار سابقة'}` : 'ما فيه أضرار.'}</p>
          )}
          {shot?.inspectError && (
            <p className="ins-err">
              الصورة محفوظة، لكن تعذّر الفحص الآلي.{' '}
              <button type="button" className="ins-textbtn" onClick={() => runInspect(view)} disabled={!shot.photo}>أعد الفحص</button>
            </p>
          )}
        </div>

        {damages.length > 0 && (
          <ul className="ins-mini">
            {damages.map((d) => (
              <li key={d.damage_id}>
                <span className="aj-tag">سابق</span> {TYPE_LABEL[d.type]} — {partLabel(d.part)}
                <span className="aj-muted aj-small"> • {SEVERITY_LABEL[d.severity]} • ثقة {pct(d.confidence)}</span>
              </li>
            ))}
          </ul>
        )}

        <input ref={input} type="file" accept="image/*" capture="environment" hidden onChange={onFile} />
        <input ref={many} type="file" accept="image/*" multiple hidden onChange={onFiles} />
        <div className="ins-actions">
          {canShoot && (
            <button type="button" className="aj-btn aj-btn-ink" onClick={() => input.current?.click()}>
              {shot?.state === 'error' ? 'صوّر مرة ثانية' : `صوّر ${VIEW_LABEL[view]}`}
            </button>
          )}
          {!locked && doneCount < 8 && canBulk() && (
            <button type="button" className="aj-btn aj-btn-ghost" onClick={() => many.current?.click()}>ارفع الصور كلها مرة وحدة</button>
          )}
          {!locked && doneCount > 0 && doneCount < 8 && canBulk() && (
            <button type="button" className="aj-btn aj-btn-ghost" onClick={fillRest}>املأ باقي الزوايا (صور العرض)</button>
          )}
          {shot?.state === 'done' && idx < 7 && (
            <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setIdx(idx + 1)}>الزاوية التالية {Icon.arrow}</button>
          )}
        </div>
      </div>
    </section>
  )
}
