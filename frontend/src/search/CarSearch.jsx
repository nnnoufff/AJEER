// Member 3 — search and compare cars across offices (Booking / Turo style: filters on top, results grid).
// Data: the demo store (VITE_DEMO, default) or GET /cars/search through the gateway (see source.js).
import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Empty, Icon } from '../ui/index.js'
import { CATEGORIES } from '../demo/data.js'
import { DEFAULT_FROM, DEFAULT_TO, toIso } from '../demo/dates.js'
import { search } from '../demo/logic.js'
import { useDemo } from '../demo/store.jsx'
import CarCard from './CarCard.jsx'
import { DEMO, useApiSearch } from './source.js'
import './search.css'

// Office ratings exist in the demo data only; the API has none yet.
const SORTS = DEMO ? [['price', 'الأرخص'], ['rating', 'الأعلى تقييماً']] : [['price', 'الأرخص']]

const carsWord = (n) => (n === 1 ? 'سيارة وحدة' : n === 2 ? 'سيارتين' : n <= 10 ? `${n} سيارات` : `${n} سيارة`)
const officesWord = (n) => (n === 1 ? 'مكتب واحد' : n === 2 ? 'مكتبين' : `${n} مكاتب`)

export default function CarSearch() {
  const { cars, bookings } = useDemo()
  const [p, setP] = useSearchParams()
  const from = p.get('from') || DEFAULT_FROM()
  const to = p.get('to') || DEFAULT_TO()
  const cat = p.get('cat') || ''
  const budget = Number(p.get('budget')) || 0
  const sort = p.get('sort') || 'price'
  const set = (k, v) => { const n = new URLSearchParams(p); v ? n.set(k, v) : n.delete(k); setP(n, { replace: true }) }

  const api = useApiSearch({ startAt: toIso(from), endAt: toIso(to), category: cat, maxDailyRate: budget, enabled: !DEMO })
  const res = useMemo(() => {
    const r = DEMO ? search({ cars, bookings, start: toIso(from), end: toIso(to), cat, budget }) : { offers: api.offers, alternatives: api.alternatives }
    if (sort === 'rating') r.offers = [...r.offers].sort((a, b) => (b.office.rating ?? 0) - (a.office.rating ?? 0))
    return r
  }, [cars, bookings, from, to, cat, budget, sort, api.offers, api.alternatives])

  const qs = `?from=${from}&to=${to}`
  const catLabel = CATEGORIES.find((c) => c.id === cat)?.label

  return (
    <div className="aj-wrap aj-section">
      <h1 className="aj-h2">السيارات المتاحة</h1>

      <div className="aj-filters">
        <label className="aj-filter"><span>المدينة</span>
          <select className="aj-input" defaultValue="riyadh"><option value="riyadh">الرياض</option></select>
        </label>
        <label className="aj-filter"><span>الاستلام</span>
          <input className="aj-input" type="date" value={from} onChange={(e) => set('from', e.target.value)} />
        </label>
        <label className="aj-filter"><span>الإرجاع</span>
          <input className="aj-input" type="date" value={to} min={from} onChange={(e) => set('to', e.target.value)} />
        </label>
        <label className="aj-filter"><span>الميزانية لليوم</span>
          <select className="aj-input" value={budget || ''} onChange={(e) => set('budget', e.target.value)}>
            <option value="">أي سعر</option>
            {[...new Set([200, 300, 400, 500, ...(budget ? [budget] : [])])].sort((a, b) => a - b).map((b) => <option key={b} value={b}>حتى {b} ريال</option>)}
          </select>
        </label>
      </div>

      <div className="aj-filter-row">
        <div className="aj-chips" role="group" aria-label="الفئة">
          <button type="button" className={!cat ? 'on' : ''} aria-pressed={!cat} onClick={() => set('cat', '')}>الكل</button>
          {CATEGORIES.map((c) => (
            <button key={c.id} type="button" className={cat === c.id ? 'on' : ''} aria-pressed={cat === c.id} onClick={() => set('cat', c.id)}>{c.label}</button>
          ))}
        </div>
        <label className="aj-sort">
          <span className="aj-muted aj-small">الترتيب</span>
          <select className="aj-input" value={sort} onChange={(e) => set('sort', e.target.value)}>
            {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
      </div>

      {res.alternatives && res.offers.length > 0 && (
        <div className="aj-alt" role="status">
          {Icon.alert}
          <p>ما فيه {catLabel ?? 'سيارات'}{budget ? ` حتى ${budget} ريال` : ''} بهالتواريخ. هذي أقرب البدائل.</p>
        </div>
      )}
      {!res.alternatives && <p className="aj-muted aj-count">{carsWord(res.offers.length)} من {officesWord(new Set(res.offers.map((o) => o.office.id)).size)}</p>}

      {!DEMO && api.error ? (
        <Empty title="تعذّر جلب السيارات" text="تأكد إن الخادم شغّال وحاول مرة ثانية." />
      ) : !DEMO && api.loading ? (
        <p className="aj-muted" role="status">جاري البحث…</p>
      ) : res.offers.length ? (
        <div className="aj-results">{res.offers.map((o) => <CarCard key={o.car.id} offer={o} qs={qs} />)}</div>
      ) : (
        <Empty title="ما فيه سيارات متاحة بهالتواريخ" text="جرّب تواريخ ثانية." />
      )}
    </div>
  )
}
