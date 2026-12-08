// Member 3 — car details and booking box (Airbnb style: photo, facts, terms, sticky price box).
// Data: the demo store (VITE_DEMO, default) or the API: the offer passed from the results card
// (or GET /companies/{id}/cars), the office's terms from GET /terms/{company_id}, availability from GET /cars/search.
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Empty, Icon, Rating } from '../ui/index.js'
import { companyCars } from '../api/gateway.js'
import { CATEGORIES, img } from '../demo/data.js'
import { DEFAULT_FROM, DEFAULT_TO, toIso } from '../demo/dates.js'
import { days as countDays, HIDDEN_FROM_RENTERS, INSURANCE, isAvailable, num, officeOf } from '../demo/logic.js'
import { useDemo } from '../demo/store.jsx'
import { DEMO, offerFromApi, useApiSearch, useApiTerms, useCompanies } from './source.js'
import './search.css'

// API mode: the car comes from the results card (router state); on a direct link, look it up in each office's fleet.
function useApiCar(carId, passed) {
  const companies = useCompanies()
  const [found, setFound] = useState(passed ?? null)
  const [missing, setMissing] = useState(false)
  useEffect(() => {
    if (DEMO || found) return
    const ids = Object.keys(companies)
    if (!ids.length) return
    Promise.all(ids.map((id) => companyCars(id).then((r) => r.cars).catch(() => [])))
      .then((lists) => {
        const c = lists.flat().find((x) => x.car_id === carId)
        if (!c) return setMissing(true)
        // Terms are filled from GET /terms below; days/total are recomputed from the dates.
        setFound(offerFromApi({ car: c, company_name: c.company_id, days: 1, total_sar: c.daily_rate_sar, insurance_type: null, deductible_sar: null }, companies))
      })
  }, [carId, companies, found])
  return { offer: found, missing }
}

export default function CarDetails() {
  const { carId } = useParams()
  const { state } = useLocation()
  const [p, setP] = useSearchParams()
  const go = useNavigate()
  const demo = useDemo()
  const from = p.get('from') || DEFAULT_FROM()
  const to = p.get('to') || DEFAULT_TO()
  const set = (k, v) => { const x = new URLSearchParams(p); x.set(k, v); setP(x, { replace: true }) }

  // ---- data, from either source ----
  const apiCar = useApiCar(carId, DEMO ? null : state?.offer)
  const apiTerms = useApiTerms(DEMO ? null : apiCar.offer?.office.id)
  const apiAvail = useApiSearch({ startAt: toIso(from), endAt: toIso(to), enabled: !DEMO })

  let car, office, t, free
  if (DEMO) {
    car = demo.cars.find((c) => c.id === carId)
    office = car && officeOf(car.office)
    t = office?.terms
    free = car && !HIDDEN_FROM_RENTERS.includes(car.status) && isAvailable(car.id, toIso(from), toIso(to), demo.bookings)
  } else {
    car = apiCar.offer?.car
    office = apiCar.offer?.office
    t = apiTerms.terms ?? office?.terms
    free = !apiAvail.loading && apiAvail.offers.some((o) => o.car.id === carId)
  }

  if ((DEMO && !car) || (!DEMO && apiCar.missing)) {
    return <div className="aj-wrap aj-section"><Empty title="السيارة غير موجودة" action={<Link className="aj-btn aj-btn-ink" to="/search">رجوع للبحث</Link>} /></div>
  }
  if (!car || !t) return <div className="aj-wrap aj-section"><p className="aj-muted" role="status">جاري التحميل…</p></div>

  const n = countDays(toIso(from), toIso(to))
  const facts = [
    [Icon.seat, `${car.seats} مقاعد`],
    [Icon.car, CATEGORIES.find((c) => c.id === car.cat)?.label],
    [Icon.gauge, 'أوتوماتيك'],
    [Icon.shield, INSURANCE[t.insurance]],
  ].filter(([, l]) => l)
  const terms = [
    ['التأمين', t.insurance === 'comprehensive' ? `شامل، والتحمّل ${num(t.deductible ?? 0)} ريال` : 'ضد الغير: أي ضرر جديد عليك كامل'],
    // Late return follows the TGA regulation (4801, Art. 35), not a per-office hourly price.
    ['التأخير', 'بالساعة حتى 4 ساعات، وبعدها يوم كامل'],
    t.fuelFeeEighth != null && ['الوقود', `يُسلَّم ممتلئ · ${t.fuelFeeEighth} ريال لكل ثُمن ناقص`],
    t.kmPerDay != null && ['الكيلومترات', `${t.kmPerDay} كم يومياً`],
    t.minAge != null && ['العمر', `${t.minAge} سنة وفوق`],
  ].filter(Boolean)

  return (
    <div className="aj-wrap aj-section">
      <Link to={`/search?from=${from}&to=${to}`} className="aj-back">{Icon.back} النتائج</Link>
      <div className="aj-detail">
        <div>
          <div className="aj-detail-photo">
            {car.photo ? <img src={img(car.photo, 1400)} alt={`${car.name} ${car.year}`} /> : <span className="aj-noimg" aria-hidden="true">{Icon.car}</span>}
          </div>
          <div className="aj-detail-head">
            <h1 className="aj-h2">{car.name} {car.year}</h1>
            <p className="aj-muted">
              {[office.name, [office.area, office.city].filter(Boolean).join('، ')].filter(Boolean).join(' · ')}
              {office.rating != null && <> · <Rating value={office.rating} trips={office.trips} /></>}
            </p>
          </div>
          <ul className="aj-facts">{facts.map(([i, l]) => <li key={l}>{i}{l}</li>)}</ul>

          <h2 className="aj-h4 aj-sub">شروط المكتب</h2>
          <div className="aj-terms">
            {terms.map(([k, v]) => <div key={k} className="aj-kv"><span>{k}</span><span>{v}</span></div>)}
          </div>
          <Link to={`/policy/${office.id}`} className="aj-link">الوثيقة كاملة {Icon.arrow}</Link>

          <h2 className="aj-h4 aj-sub">كيف يتم الاستلام</h2>
          <ol className="aj-how">
            <li><span>{Icon.camera}</span>تصوّر السيارة 8 صور من الجوال</li>
            <li><span>{Icon.shield}</span>النظام يسجّل الأضرار الموجودة</li>
            <li><span>{Icon.key}</span>تستلم المفتاح وتمشي</li>
          </ol>
        </div>

        <aside className="aj-book">
          <p className="aj-book-price"><b>{num(car.price)}</b> ريال/يوم</p>
          <div className="aj-book-dates">
            <label><span>الاستلام</span><input type="date" value={from} onChange={(e) => set('from', e.target.value)} /></label>
            <label><span>الإرجاع</span><input type="date" value={to} min={from} onChange={(e) => set('to', e.target.value)} /></label>
          </div>
          <div className="aj-kv"><span>{num(car.price)} × {n} {n === 1 ? 'يوم' : n === 2 ? 'يومين' : 'أيام'}</span><span>{num(car.price * n)} ريال</span></div>
          <div className="aj-kv total"><span>الإجمالي</span><span>{num(car.price * n)} ريال</span></div>
          {free ? (
            <button type="button" className="aj-btn aj-btn-ink aj-btn-block" onClick={() => go(`/checkout/${car.id}?from=${from}&to=${to}`, { state: DEMO ? null : { offer: apiCar.offer } })}>احجز</button>
          ) : !DEMO && apiAvail.loading ? (
            <p className="aj-muted aj-small" role="status">نتأكد من التوفر…</p>
          ) : (
            <p className="aj-alt-inline">{Icon.alert} محجوزة بهالتواريخ</p>
          )}
          <p className="aj-muted aj-small aj-center">ما ينخصم شي إذا رفض المكتب</p>
        </aside>
      </div>
    </div>
  )
}
