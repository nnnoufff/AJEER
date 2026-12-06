// Member 1 — pickup: guided 8-view capture -> uploadPhoto (stage pickup) + inspect per view
// -> pickup report (pre-existing damages) -> renter taps "أقر بتقرير الاستلام" -> acknowledgePickup (contracted -> active).
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { config } from '../api/config.js'
import { acknowledgePickup, getRental } from '../api/gateway.js'
import { Icon } from '../ui/index.js'
import Blueprint from './Blueprint.jsx'
import CaptureFlow from './CaptureFlow.jsx'
import PhotoOverlay from './PhotoOverlay.jsx'
import { useGeo } from './device.js'
import { RentalHead, useShots } from './shared.jsx'
import { CAPTURE_ORDER, RENTAL_STATUS, SEVERITY_LABEL, TYPE_LABEL, VIEW_LABEL, partLabel, pct } from './labels.js'
import './inspection.css'

export default function PickupCapture() {
  const { rentalId } = useParams()
  const [rental, setRental] = useState(null)
  const [loadError, setLoadError] = useState(false)
  const [shots, setShot] = useShots()
  const [geo, retryGeo] = useGeo()
  const [sel, setSel] = useState(null)
  const [ack, setAck] = useState({ state: 'idle' }) // idle | sending | done | error
  const [agree, setAgree] = useState(false)

  useEffect(() => {
    getRental(rentalId).then(setRental).catch(() => setLoadError(true))
  }, [rentalId])

  const allDone = CAPTURE_ORDER.every((v) => shots[v]?.state === 'done')
  const failedInspect = CAPTURE_ORDER.filter((v) => shots[v]?.inspectError)
  const damages = CAPTURE_ORDER.flatMap((v) => (shots[v]?.damages ?? []).map((d) => ({ ...d, view: v, _key: `${v}:${d.damage_id}` })))
  const selected = damages.find((d) => d._key === sel) ?? damages[0]
  // Outside mock mode the gateway only accepts the acknowledgement while the rental is contracted.
  const statusBlocks = !config.mock && rental && rental.status !== 'contracted'

  async function acknowledge() {
    setAck({ state: 'sending' })
    try {
      const r = await acknowledgePickup(rentalId)
      setRental(r)
      setAck({ state: 'done' })
    } catch {
      setAck({ state: 'error' })
    }
  }

  return (
    <>
      <RentalHead rental={rental} rentalId={rentalId} title="فحص الاستلام" lead="صوّر السيارة من 8 زوايا. نفحص كل صورة ونوثّق الأضرار الموجودة قبل الاستلام، فما تنحسب عليك عند التسليم." />
      {loadError && <p className="aj-wrap ins-err" role="alert">تعذّر تحميل بيانات العقد. تقدر تكمل التصوير، وتأكد من رقم العقد.</p>}
      {statusBlocks && (
        <div className="aj-wrap"><div className="aj-note"><p>تم الإقرار بتقرير الاستلام لهذا العقد مسبقاً، أو العقد في مرحلة لاحقة.</p></div></div>
      )}

      <CaptureFlow rentalId={rentalId} stage="pickup" shots={shots} setShot={setShot} geo={geo} onRetryGeo={retryGeo} inspectEach locked={ack.state === 'done'} />

      {allDone && (
        <section className="aj-wrap ins-report" aria-labelledby="pickup-report">
          <h2 id="pickup-report" className="aj-h2">تقرير الاستلام</h2>
          <p className="aj-lead">
            {damages.length ? `وثّقنا ${damages.length} ${damages.length === 1 ? 'ضرراً سابقاً' : 'أضرار سابقة'} على السيارة قبل استلامك. هذي الأضرار ما تنحسب عليك.` : 'ما رصدنا أي ضرر ظاهر في الصور الثمان.'}
          </p>
          {failedInspect.length > 0 && (
            <p className="ins-err" role="alert">تعذّر الفحص الآلي لزوايا: {failedInspect.map((v) => VIEW_LABEL[v]).join('، ')}. الصور محفوظة؛ أعد الفحص من الأعلى أو راجع الموظف.</p>
          )}

          {damages.length > 0 && (
            <div className="ins-grid">
              <div className="ins-panel">
                <Blueprint dots={damages.map((d) => ({ id: d._key, view: d.view, tone: 'old' }))} selected={selected?._key} onDot={setSel} label="أماكن الأضرار السابقة" />
                <ul className="ins-list">
                  {damages.map((d) => (
                    <li key={d._key}>
                      <button type="button" className={selected?._key === d._key ? 'on' : ''} aria-pressed={selected?._key === d._key} onClick={() => setSel(d._key)}>
                        <span className="aj-tag">سابق</span>
                        <span>{TYPE_LABEL[d.type]} — {partLabel(d.part)}</span>
                        <span className="aj-muted aj-small">{VIEW_LABEL[d.view]} • {SEVERITY_LABEL[d.severity]} • ثقة {pct(d.confidence)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
              {selected && (
                <div>
                  <PhotoOverlay
                    src={shots[selected.view]?.url}
                    alt={`صورة ${VIEW_LABEL[selected.view]} مع الضرر محدداً`}
                    tag={VIEW_LABEL[selected.view]}
                    boxes={(shots[selected.view]?.damages ?? []).map((d) => ({ id: `${selected.view}:${d.damage_id}`, bbox: d.bbox, tone: 'old', label: TYPE_LABEL[d.type] }))}
                    selected={selected._key}
                    onSelect={setSel}
                  />
                  <p className="aj-muted aj-small ins-cap-note">{TYPE_LABEL[selected.type]} {SEVERITY_LABEL[selected.severity]} — {partLabel(selected.part)}.</p>
                </div>
              )}
            </div>
          )}

          <div className="ins-ack">
            {ack.state === 'done' ? (
              <div className="ins-ok" role="status">
                <p><strong>{Icon.check} تم الإقرار بتقرير الاستلام.</strong> العقد الحين {RENTAL_STATUS[rental?.status] ?? 'ساري'}. رحلة سعيدة!</p>
                <Link className="aj-link" to={`/chat/${rentalId}`}>عندك سؤال عن عقدك؟ اسأل أجير {Icon.arrow}</Link>
              </div>
            ) : (
              <>
                <label className="ins-check">
                  <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
                  <span>اطلعت على الصور والأضرار الموثقة أعلاه، وأقر بأنها حالة السيارة عند الاستلام.</span>
                </label>
                <button type="button" className="aj-btn aj-btn-ink" disabled={!agree || ack.state === 'sending' || statusBlocks} onClick={acknowledge}>
                  {ack.state === 'sending' ? 'جاري الإرسال…' : 'أقر بتقرير الاستلام'}
                </button>
                {ack.state === 'error' && <p className="ins-err" role="alert">تعذّر إرسال الإقرار. حاول مرة ثانية.</p>}
              </>
            )}
          </div>
        </section>
      )}
    </>
  )
}
