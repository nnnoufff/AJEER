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

const STATE_TEXT = { uploading: 'جاري رفع الصورة وقفلها…', inspecting: 'جاري فحص الصورة…' }

// shots: { [view]: { state: 'uploading' | 'inspecting' | 'done' | 'error', url, file, photo, damages, error, inspectError } }
export default function CaptureFlow({ rentalId, stage, shots, setShot, geo, onRetryGeo, inspectEach = false, locked = false }) {
  const [idx, setIdx] = useState(() => Math.max(0, CAPTURE_ORDER.findIndex((v) => !shots[v])))
  const input = useRef(null)
  const view = CAPTURE_ORDER[idx]
  const shot = shots[view]
  const doneCount = CAPTURE_ORDER.filter((v) => shots[v]?.state === 'done').length
  const geoReady = geo.state === 'ok' || geo.state === 'mock'
  const busy = shot && (shot.state === 'uploading' || shot.state === 'inspecting')
  const canShoot = geoReady && !locked && !busy && (!shot || shot.state === 'error')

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

  async function onFile(e) {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    const v = view
    if (shots[v]?.url) URL.revokeObjectURL(shots[v].url)
    setShot(v, { state: 'uploading', url: URL.createObjectURL(file), file, error: null, damages: [] })
    try {
      const photo = await uploadPhoto(rentalId, {
        stage, view: v, takenAt: new Date().toISOString(), lat: geo.lat, lng: geo.lng, deviceId: getDeviceId(), file,
      })
      setShot(v, { photo, state: inspectEach ? 'inspecting' : 'done' })
    } catch {
      setShot(v, { state: 'error', error: 'تعذّر رفع الصورة. تأكد من الاتصال وصوّر مرة ثانية.' })
      return
    }
    if (inspectEach) await runInspect(v)
    const next = CAPTURE_ORDER.findIndex((x, i) => i !== idx && !shots[x])
    if (next >= 0) setIdx(next)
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
            tag={shot.photo ? `مقفلة • sha256 ${shot.photo.sha256.slice(0, 6)}…` : null}
            boxes={damages.map((d) => ({ id: d.damage_id, bbox: d.bbox, tone: 'old', label: `${TYPE_LABEL[d.type]} — ${partLabel(d.part)}` }))}
          />
        ) : (
          <div className="ins-frame" aria-hidden="true"><span>{VIEW_LABEL[view]}</span></div>
        )}

        <div className="ins-status" aria-live="polite">
          {busy && <p className="aj-muted"><span className="ins-spin" /> {STATE_TEXT[shot.state]}</p>}
          {shot?.error && <p className="ins-err" role="alert">{shot.error}</p>}
          {geo.state === 'asking' && <p className="aj-muted">جاري تحديد الموقع…</p>}
          {geo.state === 'denied' && (
            <p className="ins-err" role="alert">
              نحتاج موقعك لتوثيق الصور. فعّل الموقع للمتصفح ثم{' '}
              <button type="button" className="ins-textbtn" onClick={onRetryGeo}>حاول مرة ثانية</button>
            </p>
          )}
          {geo.state === 'mock' && <p className="aj-muted aj-small">وضع تجريبي: الموقع غير متاح، استخدمنا موقعاً تجريبياً.</p>}
          {shot?.state === 'done' && inspectEach && !shot.inspectError && (
            <p className="aj-muted">{damages.length ? `رصدنا ${damages.length} ${damages.length === 1 ? 'ضرر سابق' : 'أضرار سابقة'} في هذه الزاوية.` : 'ما رصدنا أضرار في هذه الزاوية.'}</p>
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
        <div className="ins-actions">
          {canShoot && (
            <button type="button" className="aj-btn aj-btn-ink" onClick={() => input.current?.click()}>
              {shot?.state === 'error' ? 'صوّر مرة ثانية' : `صوّر ${VIEW_LABEL[view]}`}
            </button>
          )}
          {shot?.state === 'done' && idx < 7 && (
            <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setIdx(idx + 1)}>الزاوية التالية {Icon.arrow}</button>
          )}
        </div>
        {shot?.state === 'done' && <p className="aj-muted aj-small">الصورة مقفلة بعد الرفع ولا يمكن تغييرها.</p>}
      </div>
    </section>
  )
}
