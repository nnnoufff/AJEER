// Member 4 — booking summary and payment (test payment, no card data). Booking -> requested, waiting for the office.
// Demo mode: the demo store. API mode (VITE_DEMO=false): POST /rentals, then POST /payments (purpose booking).
// TGA (regulation 4801, Art. 42 and 47): the renter sees the insurance, the deductible, the price and the cancellation
// policy, and accepts them before paying. The booking number is the reference.
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { Icon, Progress } from '../../ui/index.js'
import { img } from '../../demo/data.js'
import { DEFAULT_FROM, DEFAULT_TO, toIso } from '../../demo/dates.js'
import { days as countDays, fLong, num, officeOf } from '../../demo/logic.js'
import { useDemo } from '../../demo/store.jsx'
import { companyCars, companyTerms, createRental, myLicence, pay } from '../../api/gateway.js'
import { getToken } from '../../api/config.js'
import { DEMO, offerFromApi, termsFromPolicy, useCompanies } from '../../search/source.js'
import '../pages.css'

const METHODS = [['mada', 'مدى'], ['apple', 'Apple Pay'], ['card', 'بطاقة ائتمانية']]
export const CANCEL_POLICY = 'إلغاء مجاني قبل ما يقبل المكتب. بعد القبول، حسب شروط المكتب.'
const ERRORS = {
  car_unavailable: 'السيارة انحجزت بهالتواريخ. اختر تواريخ ثانية.',
  invalid_dates: 'تاريخ الإرجاع لازم يكون بعد الاستلام.',
  not_logged_in: 'سجّل دخولك عشان تكمل الحجز.',
  session_expired: 'انتهت الجلسة. سجّل دخولك مرة ثانية.',
  wrong_role: 'الحجز من حساب عميل، مو حساب مكتب.',
  licence_required: 'أدخل تاريخ انتهاء رخصة القيادة.',
  licence_expired: 'رخصتك تنتهي قبل موعد الإرجاع. جدّدها أو اختر تواريخ أقصر.',
}

const insuranceText = (t) => (t?.insurance === 'comprehensive'
  ? `شامل، والتحمّل ${num(t.deductible ?? 0)} ريال للحادث`
  : t?.insurance === 'third_party' ? 'ضد الغير: أي ضرر جديد عليك كامل' : '—')

export default function Checkout() {
  return DEMO ? <DemoCheckout /> : <ApiCheckout />
}

function DemoCheckout() {
  const { carId } = useParams()
  const [p] = useSearchParams()
  const { cars, book, session, login } = useDemo()
  const car = cars.find((c) => c.id === carId) ?? cars[0]
  const office = officeOf(car.office)
  const from = toIso(p.get('from') || DEFAULT_FROM())
  const to = toIso(p.get('to') || DEFAULT_TO())
  const pay = async () => {
    if (session?.role !== 'renter') login('renter')
    await new Promise((r) => setTimeout(r, 1200))
    return { id: book(car.id, from, to) }
  }
  return <CheckoutView car={car} office={office} terms={office.terms} from={from} to={to} onPay={pay} />
}

// API mode: the car comes from the car page (router state) or from its office's fleet on a direct link.
function ApiCheckout() {
  const { carId } = useParams()
  const [p] = useSearchParams()
  const { state, pathname, search } = useLocation()
  const { session } = useDemo()
  const companies = useCompanies()
  const [offer, setOffer] = useState(state?.offer ?? null)
  const [missing, setMissing] = useState(false)
  const [terms, setTerms] = useState(null)
  const [termsError, setTermsError] = useState(false)
  const [licence, setLicence] = useState('') // YYYY-MM-DD, stored by the gateway after the first booking
  const [stored, setStored] = useState('') // the licence date the gateway already has
  useEffect(() => { myLicence().then((r) => { if (r.licence_expiry) { setLicence(r.licence_expiry); setStored(r.licence_expiry) } }).catch(() => {}) }, [])
  const from = toIso(p.get('from') || DEFAULT_FROM())
  const to = toIso(p.get('to') || DEFAULT_TO())

  useEffect(() => {
    if (offer) return
    const ids = Object.keys(companies)
    if (!ids.length) return
    Promise.all(ids.map((id) => companyCars(id).then((r) => r.cars).catch(() => []))).then((lists) => {
      const c = lists.flat().find((x) => x.car_id === carId)
      if (!c) return setMissing(true)
      setOffer(offerFromApi({ car: c, company_name: c.company_id, days: 1, total_sar: c.daily_rate_sar, insurance_type: null, deductible_sar: null }, companies))
    })
  }, [carId, companies, offer])

  const companyId = offer?.office.id
  useEffect(() => {
    if (!companyId) return
    companyTerms(companyId).then((t) => setTerms(termsFromPolicy(t))).catch(() => setTermsError(true))
  }, [companyId])

  if (session?.role !== 'renter' || !getToken()) {
    const next = encodeURIComponent(pathname + search)
    return (
      <div className="aj-wrap aj-section aj-narrow">
        <div className="aj-done">
          <span className="aj-done-i">{Icon.user}</span>
          <h1 className="aj-h2">سجّل دخولك عشان تحجز</h1>
          <p className="aj-muted">الحجز يكون باسمك، وتتابعه من «حجوزاتي».</p>
        </div>
        <div className="aj-btns aj-center-row">
          <Link to={`/login?next=${next}`} className="aj-btn aj-btn-ink">تسجيل الدخول</Link>
          <Link to={`/signup?next=${next}`} className="aj-btn aj-btn-ghost">إنشاء حساب</Link>
        </div>
      </div>
    )
  }
  if (missing) return <div className="aj-wrap aj-section"><p role="alert">السيارة غير موجودة. <Link className="aj-link" to="/search">رجوع للبحث</Link></p></div>
  if (termsError) return <div className="aj-wrap aj-section"><p role="alert">تعذّر تحميل شروط المكتب، فما نقدر نكمل الحجز الحين. حاول بعد شوي.</p></div>
  if (!offer || !terms?.insurance) return <div className="aj-wrap aj-section"><p className="aj-muted" role="status">جاري التحميل…</p></div>

  const payNow = async () => {
    const r = await createRental({ carId, startAt: from, endAt: to, licenceExpiry: licence || null })
    await pay(r.rental_id, 'booking')
    return { id: r.rental_id, total: r.total_sar }
  }
  return <CheckoutView car={offer.car} office={offer.office} terms={terms} from={from} to={to} onPay={payNow}
    licence={{ value: licence, set: setLicence, stored }} />
}

function CheckoutView({ car, office, terms, from, to, onPay, licence = null }) {
  const [p] = useSearchParams()
  const [method, setMethod] = useState('mada')
  const [agree, setAgree] = useState(false)
  const [state, setState] = useState('idle') // idle | paying | done
  const [error, setError] = useState('')
  const [done, setDone] = useState(null)
  const n = countDays(from, to)
  // TGA 4801 Art. 47: a valid licence for the whole rental, checked before booking (the gateway checks it too).
  const returnDay = (to ?? '').slice(0, 10)
  const licenceOk = !licence || (licence.value && licence.value >= returnDay)
  const total = car.price * n

  const pay = async () => {
    setState('paying')
    setError('')
    try {
      setDone(await onPay())
      setState('done')
    } catch (e) {
      setError(ERRORS[e?.code] ?? 'ما تم الدفع. حاول مرة ثانية.')
      setState('idle')
    }
  }

  if (state === 'done') {
    return (
      <div className="aj-wrap aj-section aj-narrow">
        <div className="aj-done">
          <span className="aj-done-i">{Icon.check}</span>
          <h1 className="aj-h2">تم الدفع</h1>
          <p className="aj-muted">طلبك عند {office.name}. تابعه في حجوزاتي.</p>
        </div>
        <div className="aj-card">
          <Progress steps={['الدفع', 'موافقة المكتب', 'الاستلام']} at={1} />
        </div>
        <div className="aj-btns aj-center-row">
          <Link to="/my/bookings" className="aj-btn aj-btn-ink">حجوزاتي</Link>
          <Link to="/search" className="aj-btn aj-btn-ghost">رجوع للبحث</Link>
        </div>
        <p className="aj-muted aj-small aj-center">رقم الحجز {done?.id}{done?.total ? ` · المدفوع ${num(done.total)} ريال` : ''}</p>
      </div>
    )
  }

  return (
    <div className="aj-wrap aj-section">
      <Link to={`/cars/${car.id}?from=${p.get('from') || ''}&to=${p.get('to') || ''}`} className="aj-back">{Icon.back} السيارة</Link>
      <h1 className="aj-h2">تأكيد الحجز</h1>
      <div className="aj-checkout">
        <section className="aj-card aj-pay">
          <div className="aj-policy-box">
            <h3 className="aj-h4">التأمين</h3>
            <p className="aj-small">{insuranceText(terms)}</p>
          </div>
          <div className="aj-policy-box">
            <h3 className="aj-h4">سياسة الإلغاء</h3>
            <p className="aj-small">{CANCEL_POLICY}</p>
          </div>
          {licence && !(licence.stored && licence.stored >= returnDay) && (
            <div className="aj-field">
              <label htmlFor="aj-licence" className="aj-h4">تاريخ انتهاء رخصة القيادة</label>
              <input id="aj-licence" className="aj-input" type="date" value={licence.value} min={returnDay}
                onChange={(e) => licence.set(e.target.value)} aria-describedby="aj-licence-h" />
              {licence.value && !licenceOk && <p id="aj-licence-h" className="aj-small aj-auth-error">رخصتك تنتهي قبل موعد الإرجاع.</p>}
            </div>
          )}
          <label className="aj-consent">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            <span>اطلعت على السعر والتأمين ({insuranceText(terms)}) وسياسة الإلغاء و<Link to={`/policy/${office.id}`} className="aj-link">شروط المكتب</Link>، وأوافق عليها.</span>
          </label>

          <h2 className="aj-h4">طريقة الدفع</h2>
          <div className="aj-methods" role="radiogroup" aria-label="طريقة الدفع">
            {METHODS.map(([v, l]) => (
              <button key={v} type="button" role="radio" aria-checked={method === v} className={method === v ? 'on' : ''} onClick={() => setMethod(v)}>
                <span className="aj-radio" />{l}
              </button>
            ))}
          </div>
          <p className="aj-test">{Icon.lock} دفع تجريبي</p>

          {error && <p className="aj-auth-error" role="alert">{error}</p>}
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" disabled={!agree || !licenceOk || state === 'paying'} onClick={pay}>
            {state === 'paying' ? 'جاري الدفع…' : `ادفع ${num(total)} ريال`}
          </button>
        </section>

        <aside className="aj-card aj-summary">
          <div className="aj-summary-car">
            {car.photo ? <img src={img(car.photo, 400)} alt="" /> : <span className="aj-noimg" aria-hidden="true">{Icon.car}</span>}
            <div>
              <p className="aj-h4">{car.name} {car.year}</p>
              <p className="aj-muted aj-small">{[office.name, office.area].filter(Boolean).join(' · ')}</p>
            </div>
          </div>
          <div className="aj-kv"><span>الاستلام</span><span>{fLong(from)}</span></div>
          <div className="aj-kv"><span>الإرجاع</span><span>{fLong(to)}</span></div>
          <div className="aj-kv"><span>التأمين</span><span>{insuranceText(terms)}</span></div>
          <div className="aj-kv"><span>{num(car.price)} × {n}</span><span>{num(total)} ريال</span></div>
          <div className="aj-kv total"><span>الإجمالي</span><span>{num(total)} ريال</span></div>
        </aside>
      </div>
    </div>
  )
}
