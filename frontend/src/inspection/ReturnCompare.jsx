// Member 1 — return: uploadPhoto (stage return) for 8 views -> completeReturn() returns the Claim
// (the gateway runs vision /compare) -> before/after with overlay, tags جديد / سابق / يحتاج تأكيد,
// staff confirm or reject needs_confirmation with reviewDamage(), "صورة معدّلة" when photo_status is tampered.
import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { config } from '../api/config.js'
import { completeReturn, getClaim, getRental, reviewDamage } from '../api/gateway.js'
import { photoSrc } from '../api/vision.js'
import { Icon } from '../ui/index.js'
import Blueprint from './Blueprint.jsx'
import CaptureFlow from './CaptureFlow.jsx'
import PhotoOverlay from './PhotoOverlay.jsx'
import { useGeo } from './device.js'
import { RentalHead, useShots } from './shared.jsx'
import { CAPTURE_ORDER, CLAIM_STATUS, SEVERITY_LABEL, STATUS_TAG, TYPE_LABEL, VIEW_LABEL, partLabel, pct } from './labels.js'
import './inspection.css'

const TONE = { new: 'bad', confirmed: 'bad', needs_confirmation: 'warn', pre_existing: 'old', rejected: 'old' }
const FILTERS = [
  { id: 'all', label: 'الكل' },
  { id: 'new', label: 'جديد', match: ['new', 'confirmed'] },
  { id: 'needs_confirmation', label: 'يحتاج تأكيد', match: ['needs_confirmation'] },
  { id: 'pre_existing', label: 'سابق', match: ['pre_existing', 'rejected'] },
]
const REVIEW_CLOSED = ['staff_approved', 'closed', 'disputed']

export default function ReturnCompare() {
  const { rentalId } = useParams()
  const [rental, setRental] = useState(null)
  const [shots, setShot] = useShots()
  const [geo, retryGeo] = useGeo()
  const [accident, setAccident] = useState(false)
  const [claim, setClaim] = useState(null)
  const [existing, setExisting] = useState(null)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    getRental(rentalId).then(setRental).catch(() => {})
    getClaim(rentalId).then(setExisting).catch(() => {}) // 404 = no return inspection yet
  }, [rentalId])

  const allDone = CAPTURE_ORDER.every((v) => shots[v]?.state === 'done')

  async function finish() {
    setSending(true)
    setError(null)
    try {
      setClaim(await completeReturn(rentalId, accident))
      getRental(rentalId).then(setRental).catch(() => {})
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch {
      setError('تعذّر إنهاء الفحص ومقارنة الصور. تأكد أن صور الاستلام والتسليم كاملة وحاول مرة ثانية.')
    } finally {
      setSending(false)
    }
  }

  if (claim) return <ClaimView rental={rental} rentalId={rentalId} claim={claim} setClaim={setClaim} shots={shots} />

  return (
    <>
      <RentalHead rental={rental} rentalId={rentalId} title="فحص التسليم" lead="صوّر السيارة من نفس الزوايا الثمان. نقارنها بصور الاستلام ونفرّق بين الضرر الجديد والسابق." />
      {existing && (
        <div className="aj-wrap">
          <div className="aj-note">
            <p>يوجد فحص تسليم سابق لهذا العقد ({CLAIM_STATUS[existing.status] ?? existing.status}).</p>
            <button type="button" className="aj-link" onClick={() => setClaim(existing)}>عرض النتيجة {Icon.arrow}</button>
          </div>
        </div>
      )}

      <CaptureFlow rentalId={rentalId} stage="return" shots={shots} setShot={setShot} geo={geo} onRetryGeo={retryGeo} />

      <section className="aj-wrap ins-finish" aria-label="إنهاء الفحص">
        <label className="ins-check">
          <input type="checkbox" checked={accident} onChange={(e) => setAccident(e.target.checked)} />
          <span>السيارة تعرضت لحادث مروري (نطلب تقرير نجم لتحديد نسبة الخطأ)</span>
        </label>
        <button type="button" className="aj-btn aj-btn-ink" disabled={!allDone || sending} onClick={finish}>
          {sending ? 'جاري المقارنة…' : 'إنهاء الفحص ومقارنة الصور'}
        </button>
        {!allDone && <p className="aj-muted aj-small">صوّر الزوايا الثمان أولاً.</p>}
        {error && <p className="ins-err" role="alert">{error}</p>}
      </section>
    </>
  )
}

function ClaimView({ rental, rentalId, claim, setClaim, shots }) {
  const [filter, setFilter] = useState('all')
  const [sel, setSel] = useState(null)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)

  const items = claim.damages
  const count = (ids) => items.filter((i) => ids.includes(i.status)).length
  const shown = useMemo(() => {
    const f = FILTERS.find((x) => x.id === filter)
    return f.match ? items.filter((i) => f.match.includes(i.status)) : items
  }, [items, filter])
  const current = items.find((i) => i.damage.damage_id === sel) ?? shown[0] ?? items[0]
  const canReview = !REVIEW_CLOSED.includes(claim.status)
  const waiting = count(['needs_confirmation'])

  async function review(item, confirmed) {
    const id = item.damage.damage_id
    setBusy(id)
    setError(null)
    try {
      const updated = await reviewDamage(claim.claim_id, id, confirmed)
      if (config.mock) {
        // Mock mode returns the same fixture every time: show the decision locally.
        setClaim((c) => ({ ...c, damages: c.damages.map((x) => (x.damage.damage_id === id ? { ...x, status: confirmed ? 'confirmed' : 'rejected' } : x)) }))
      } else {
        setClaim(updated)
      }
    } catch {
      setError('تعذّر حفظ المراجعة. حاول مرة ثانية.')
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <RentalHead rental={rental} rentalId={rentalId} title="نتيجة المقارنة" lead="كل ضرر في صور التسليم، مقارنة بصور الاستلام. الضرر اللي يحتاج تأكيد ما ينحسب إلا إذا أكده الموظف.">
        <p className="ins-chip-status">حالة المطالبة {claim.claim_id}: <strong>{CLAIM_STATUS[claim.status] ?? claim.status}</strong></p>
      </RentalHead>

      <div className="aj-wrap">
        <dl className="ins-counts">
          <div className="bad"><dt>جديد</dt><dd>{count(['new', 'confirmed'])}</dd></div>
          <div className="warn"><dt>يحتاج تأكيد</dt><dd>{waiting}</dd></div>
          <div><dt>سابق</dt><dd>{count(['pre_existing'])}</dd></div>
          <div><dt>مرفوض</dt><dd>{count(['rejected'])}</dd></div>
        </dl>
        {waiting > 0 && canReview && <div className="aj-note"><p>فيه {waiting} {waiting === 1 ? 'ضرر يحتاج' : 'أضرار تحتاج'} تأكيد الموظف قبل اعتماد المطالبة.</p></div>}
      </div>

      {items.length === 0 ? (
        <div className="aj-wrap"><div className="aj-empty"><h2 className="aj-h4">ما فيه أضرار في صور التسليم</h2><p className="aj-muted">السيارة رجعت بنفس حالتها.</p></div></div>
      ) : (
        <div className="aj-wrap ins-grid ins-result">
          <div className="ins-panel">
            <div className="aj-seg ins-filter" role="group" aria-label="تصفية الأضرار">
              {FILTERS.map((f) => (
                <button key={f.id} type="button" className={filter === f.id ? 'on' : ''} aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>{f.label}</button>
              ))}
            </div>
            <Blueprint
              dots={shown.map((i) => ({ id: i.damage.damage_id, view: i.damage.view, tone: TONE[i.status] }))}
              selected={current?.damage.damage_id}
              onDot={setSel}
              label="أماكن الأضرار على السيارة"
            />
            <ul className="ins-list">
              {shown.map((i) => {
                const d = i.damage
                const [label, tone] = STATUS_TAG[i.status] ?? [i.status, '']
                return (
                  <li key={d.damage_id}>
                    <button type="button" className={current?.damage.damage_id === d.damage_id ? 'on' : ''} aria-pressed={current?.damage.damage_id === d.damage_id} onClick={() => setSel(d.damage_id)}>
                      <span className={`aj-tag ${tone}`}>{label}</span>
                      <span>{TYPE_LABEL[d.type]} — {partLabel(d.part)}{i.photo_status === 'tampered' && <span className="ins-tamper-inline"> • صورة معدّلة</span>}</span>
                      <span className="aj-muted aj-small">{VIEW_LABEL[d.view]} • {SEVERITY_LABEL[d.severity]} • ثقة {pct(d.confidence)}</span>
                    </button>
                  </li>
                )
              })}
              {shown.length === 0 && <li className="aj-muted ins-none">ما فيه أضرار بهذا التصنيف.</li>}
            </ul>
          </div>

          {current && <Detail item={current} items={items} shots={shots} canReview={canReview} busy={busy === current.damage.damage_id} onReview={review} onSelect={setSel} />}
        </div>
      )}

      <div className="aj-wrap ins-foot">
        {error && <p className="ins-err" role="alert">{error}</p>}
        <Link className="aj-btn aj-btn-ink" to={`/settlement/${rentalId}`}>الانتقال للمخالصة {Icon.arrow}</Link>
      </div>
    </>
  )
}

function Detail({ item, items, shots, canReview, busy, onReview, onSelect }) {
  const d = item.damage
  const [label, tone] = STATUS_TAG[item.status] ?? [item.status, '']
  const tampered = item.photo_status === 'tampered'
  const sameView = items.filter((i) => i.damage.view === d.view)
  const afterSrc = shots[d.view]?.url ?? photoSrc(d.photo_after)

  return (
    <aside className="ins-detail" aria-live="polite">
      <div className="ins-tags">
        <span className={`aj-tag ${tone}`}>{label}</span>
        {tampered && <span className="aj-tag bad">صورة معدّلة</span>}
      </div>
      <h2 className="aj-h3">{TYPE_LABEL[d.type]} — {partLabel(d.part)}</h2>
      <p className="aj-muted">{VIEW_LABEL[d.view]} • {SEVERITY_LABEL[d.severity]}</p>

      <div className="ins-conf">
        <span>ثقة النموذج</span>
        <div className="ins-bar" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(d.confidence * 100)} aria-label="ثقة النموذج"><i style={{ width: pct(d.confidence).replace('٪', '%') }} /></div>
        <strong>{pct(d.confidence)}</strong>
      </div>

      <div className="ins-pair">
        <figure>
          <figcaption>الاستلام</figcaption>
          <PhotoOverlay src={photoSrc(d.photo_before)} alt={`صورة الاستلام — ${VIEW_LABEL[d.view]}`} path={d.photo_before} fallback={d.photo_before ? 'صورة الاستلام غير متاحة هنا' : 'ما فيه صورة استلام لهذي الزاوية'} />
        </figure>
        <figure>
          <figcaption>التسليم</figcaption>
          <PhotoOverlay
            src={afterSrc}
            alt={`صورة التسليم — ${VIEW_LABEL[d.view]} مع الأضرار محددة`}
            path={d.photo_after}
            fallback="صورة التسليم غير متاحة هنا"
            boxes={sameView.map((i) => ({ id: i.damage.damage_id, bbox: i.damage.bbox, tone: TONE[i.status], label: `${STATUS_TAG[i.status]?.[0]} — ${TYPE_LABEL[i.damage.type]}` }))}
            selected={d.damage_id}
            onSelect={onSelect}
          />
        </figure>
      </div>

      {tampered && <p className="ins-err">بصمة هذي الصورة ما تطابق المحفوظة، فتم تسجيلها في سجل التدقيق واستبعادها من الاحتساب.</p>}
      {item.status === 'pre_existing' && <p className="aj-muted">موجود في صور الاستلام، فما ينحسب على المستأجر.</p>}
      {item.status === 'rejected' && <p className="aj-muted">رفضه الموظف، فما ينحسب على المستأجر.</p>}
      {(item.status === 'new' || item.status === 'confirmed') && !tampered && (
        <p className="aj-muted">{item.decision ? 'يدخل في المخالصة حسب بند الوثيقة.' : 'ضرر جديد. يُحسب في المخالصة بعد التقدير.'}</p>
      )}

      {item.status === 'needs_confirmation' && (
        canReview ? (
          <div className="ins-review">
            <p>النموذج غير متأكد. قارن الصورتين وقرّر:</p>
            <div className="ins-actions">
              <button type="button" className="aj-btn aj-btn-ink" disabled={busy} onClick={() => onReview(item, true)}>تأكيد: ضرر جديد</button>
              <button type="button" className="aj-btn aj-btn-ghost" disabled={busy} onClick={() => onReview(item, false)}>رفض: ليس ضرراً جديداً</button>
            </div>
          </div>
        ) : <p className="aj-muted">المطالبة معتمدة، فما تقدر تغيّر المراجعة.</p>
      )}
    </aside>
  )
}
