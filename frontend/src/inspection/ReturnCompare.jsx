// Member 1 — return (renter): uploadPhoto (stage return) for the 8 views + odometer and fuel -> submitReturn.
// The rental stays active until the office presses "استلمت السيارة"; the gateway then runs vision /compare and builds
// the return report. Once the report exists this page shows it read-only: before/after with boxes, tags
// جديد / سابق / يحتاج تأكيد / مؤكد / مرفوض, "صورة معدّلة" when photo_status is tampered.
// The office reviews damages and enters repair costs in /office/review; the renter pays or disputes in /report.
import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getReport, getRental, submitReturn } from '../api/gateway.js'
import { photoSrc } from '../api/vision.js'
import { ROUTES } from '../app/routes.js'
import { Field, FuelPicker, Icon } from '../ui/index.js'
import Blueprint from './Blueprint.jsx'
import CaptureFlow from './CaptureFlow.jsx'
import PhotoOverlay from './PhotoOverlay.jsx'
import { useGeo } from './device.js'
import { RentalHead, useShots } from './shared.jsx'
import { CAPTURE_ORDER, REPORT_STATUS, SEVERITY_LABEL, STATUS_TAG, TYPE_LABEL, VIEW_LABEL, partLabel, pct } from './labels.js'
import './inspection.css'

const TONE = { new: 'bad', confirmed: 'bad', needs_confirmation: 'warn', pre_existing: 'old', rejected: 'old' }
const FILTERS = [
  { id: 'all', label: 'الكل' },
  { id: 'new', label: 'جديد', match: ['new', 'confirmed'] },
  { id: 'needs_confirmation', label: 'يحتاج تأكيد', match: ['needs_confirmation'] },
  { id: 'pre_existing', label: 'سابق', match: ['pre_existing', 'rejected'] },
]
const sar = (n) => `${Math.round(n).toLocaleString('en-US')} ريال`

export default function ReturnCompare() {
  const { rentalId } = useParams()
  const [rental, setRental] = useState(null)
  const [report, setReport] = useState(null)
  const [loadError, setLoadError] = useState(false)

  useEffect(() => {
    getRental(rentalId)
      .then((r) => {
        setRental(r)
        // The report exists only after the office received the car.
        if (r.status === 'returned' || r.status === 'closed') getReport(rentalId).then(setReport).catch(() => {})
      })
      .catch(() => setLoadError(true))
  }, [rentalId])

  if (report) return <ReportView rental={rental} rentalId={rentalId} report={report} />

  const head = <RentalHead rental={rental} rentalId={rentalId} title="فحص التسليم" lead="صوّر السيارة من نفس الزوايا الثمان، ونقارنها بصور الاستلام لما يستلم المكتب السيارة." />
  const note = (text, link) => (
    <>
      {head}
      <div className="aj-wrap ins-foot">
        <div className="aj-note"><p>{text}</p>{link}</div>
      </div>
    </>
  )

  if (loadError) return note('ما قدرنا نجيب بيانات العقد. حدّث الصفحة وحاول مرة ثانية.')
  if (!rental) return note('جاري تحميل العقد…')
  if (rental.status === 'contracted') {
    return note('ما بدأ العقد للحين. صوّر السيارة عند الاستلام أول، وبعدها يصير التسليم متاح.',
      <Link className="aj-link" to={`/pickup/${rentalId}`}>فحص الاستلام {Icon.arrow}</Link>)
  }
  if (rental.status !== 'active') {
    const text = rental.status === 'returned' || rental.status === 'closed'
      ? 'المكتب استلم السيارة، وتقرير الإرجاع يتجهز. ارجع لهذي الصفحة بعد شوي.'
      : 'هذا العقد ما وصل لمرحلة التسليم.'
    return note(text)
  }
  if (rental.odometer_km != null) return <Sent head={head} rental={rental} />
  return <Capture head={head} rentalId={rentalId} onSent={setRental} />
}

function Capture({ head, rentalId, onSent }) {
  const [shots, setShot] = useShots()
  const [geo, retryGeo] = useGeo()
  const [km, setKm] = useState('')
  const [fuel, setFuel] = useState(8)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState(null)

  const allDone = CAPTURE_ORDER.every((v) => shots[v]?.state === 'done')
  const kmOk = /^\d{1,7}$/.test(km.trim())

  async function finish() {
    setSending(true)
    setError(null)
    try {
      onSent(await submitReturn(rentalId, { odometerKm: Number(km), fuelEighths: fuel }))
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch {
      setError('تعذّر إرسال التسليم. تأكد من الاتصال وحاول مرة ثانية.')
    } finally {
      setSending(false)
    }
  }

  return (
    <>
      {head}
      <CaptureFlow rentalId={rentalId} stage="return" shots={shots} setShot={setShot} geo={geo} onRetryGeo={retryGeo} />

      <section className="aj-wrap ins-finish" aria-label="قراءات التسليم">
        <h2 className="aj-h4">قراءات السيارة</h2>
        <p className="aj-muted aj-small">المكتب يطابقها لما يستلم السيارة. الوقود والكيلومترات الزايدة تنحسب حسب سياسة المكتب.</p>
        <Field label="عداد الكيلومترات" hint="الرقم اللي في العداد الحين">
          <input className="aj-input" inputMode="numeric" dir="ltr" value={km} onChange={(e) => setKm(e.target.value.replace(/[^\d٠-٩]/g, '').replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)))} placeholder="مثال: 45210" />
        </Field>
        <div className="aj-field">
          <span className="aj-field-l">الوقود</span>
          <FuelPicker value={fuel} onChange={setFuel} />
        </div>
        <button type="button" className="aj-btn aj-btn-ink" disabled={!allDone || !kmOk || sending} onClick={finish}>
          {sending ? 'جاري الإرسال…' : 'إرسال التسليم'}
        </button>
        {!allDone && <p className="aj-muted aj-small">صوّر الزوايا الثمان أولاً.</p>}
        {allDone && !kmOk && <p className="aj-muted aj-small">اكتب قراءة العداد.</p>}
        {error && <p className="ins-err" role="alert">{error}</p>}
      </section>
    </>
  )
}

function Sent({ head, rental }) {
  return (
    <>
      {head}
      <div className="aj-wrap ins-foot">
        <div className="aj-note">
          <p><strong>{Icon.check} وصلنا التسليم.</strong> العداد {rental.odometer_km.toLocaleString('en-US')} كم، والوقود {rental.fuel_eighths}/8.</p>
          <p>سلّم المفتاح للمكتب. لما يستلم السيارة نقارن صور التسليم بصور الاستلام ويطلع لك تقرير الإرجاع هنا.</p>
        </div>
        <Link className="aj-btn aj-btn-ghost" to={ROUTES.myBookings}>حجوزاتي {Icon.arrow}</Link>
      </div>
    </>
  )
}

function ReportView({ rental, rentalId, report }) {
  const [filter, setFilter] = useState('all')
  const [sel, setSel] = useState(null)

  const items = report.damages
  const count = (ids) => items.filter((i) => ids.includes(i.status)).length
  const shown = useMemo(() => {
    const f = FILTERS.find((x) => x.id === filter)
    return f.match ? items.filter((i) => f.match.includes(i.status)) : items
  }, [items, filter])
  const current = items.find((i) => i.damage.damage_id === sel) ?? shown[0] ?? items[0]
  const waiting = count(['needs_confirmation'])
  const reviewing = report.status === 'awaiting_office_review'

  return (
    <>
      <RentalHead rental={rental} rentalId={rentalId} title="نتيجة المقارنة" lead="كل ضرر في صور التسليم، مقارنة بصور الاستلام. الضرر اللي يحتاج تأكيد ما ينحسب عليك إلا إذا أكده المكتب.">
        <p className="ins-chip-status">تقرير الإرجاع {report.report_id}: <strong>{REPORT_STATUS[report.status] ?? report.status}</strong></p>
      </RentalHead>

      <div className="aj-wrap">
        <dl className="ins-counts">
          <div className="bad"><dt>جديد</dt><dd>{count(['new', 'confirmed'])}</dd></div>
          <div className="warn"><dt>يحتاج تأكيد</dt><dd>{waiting}</dd></div>
          <div><dt>سابق</dt><dd>{count(['pre_existing'])}</dd></div>
          <div><dt>مرفوض</dt><dd>{count(['rejected'])}</dd></div>
        </dl>
        {reviewing && <div className="aj-note"><p>المكتب يراجع التقرير الحين{waiting > 0 ? `، وفيه ${waiting} ${waiting === 1 ? 'ضرر يحتاج' : 'أضرار تحتاج'} تأكيد` : ''}. المبلغ النهائي يطلع بعد ما يعتمده.</p></div>}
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

          {current && <Detail item={current} items={items} onSelect={setSel} />}
        </div>
      )}

      <div className="aj-wrap ins-foot">
        <Link className="aj-btn aj-btn-ink" to={`/report/${rentalId}`}>{report.status === 'awaiting_renter' ? 'المبلغ والدفع' : 'تقرير الإرجاع'} {Icon.arrow}</Link>
      </div>
    </>
  )
}

function Detail({ item, items, onSelect }) {
  const d = item.damage
  const [label, tone] = STATUS_TAG[item.status] ?? [item.status, '']
  const tampered = item.photo_status === 'tampered'
  const sameView = items.filter((i) => i.damage.view === d.view)
  const share = item.decision?.renter_amount_sar
  const charged = (item.status === 'new' || item.status === 'confirmed') && !tampered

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
            src={photoSrc(d.photo_after)}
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
      {item.status === 'pre_existing' && <p className="aj-muted">موجود في صور الاستلام، فما ينحسب عليك.</p>}
      {item.status === 'rejected' && <p className="aj-muted">رفضه المكتب، فما ينحسب عليك.</p>}
      {item.status === 'needs_confirmation' && <p className="aj-muted">النموذج غير متأكد منه، فالمكتب يراجعه. ما ينحسب عليك إلا إذا أكده.</p>}
      {charged && (share != null
        ? <p>حصتك من الإصلاح: <strong>{sar(share)}</strong>{item.decision.clause ? ` (${item.decision.clause.ref})` : ''}</p>
        : <p className="aj-muted">ضرر جديد. المكتب يدخل تكلفة الإصلاح من فاتورة الورشة، وحصتك محدودة بسقف عقدك.</p>)}
    </aside>
  )
}
