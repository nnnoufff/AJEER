// Member 4 — REFERENCE design for the search page (owner: Hassan, src/search/CarSearch.jsx).
// Copy the layout; replace the sample data with searchCars(). Alternatives when nothing fits the category or
// budget: same category over budget first, then other categories within budget, cheapest first.
import { useState } from 'react'
import { PageHead, useReveal } from '../../ui/index.js'
import { CARS, FILTERS, img } from './data.js'
import './reference.css'

function Card({ c }) {
  return (
    <article className="aj-car" data-reveal>
      <div className="aj-car-photo">
        <img src={img(c.photo, 900)} alt={`${c.name} ${c.year}`} loading="lazy" />
      </div>
      <div className="aj-car-body">
        <div>
          <h3 className="aj-h4">{c.name} <span className="aj-muted">{c.year}</span></h3>
          <p className="aj-muted aj-small">{c.office} • {c.ins} • {c.seats} مقاعد</p>
        </div>
        <p className="aj-price">{c.price}<small> ريال/يوم</small></p>
      </div>
    </article>
  )
}

export default function Cars() {
  const [f, setF] = useState('all')
  const list = f === 'all' ? CARS : CARS.filter((c) => c.cls === f)
  const alts = list.length ? [] : [...CARS].sort((a, b) => a.price - b.price).slice(0, 3)
  useReveal([f])

  return (
    <>
      <PageHead eyebrow="الرياض • 12 – 15 ديسمبر" title="السيارات المتوفرة" lead="من 3 مكاتب في الرياض. قارن السعر ونوع التأمين قبل لا تحجز." />
      <div className="aj-wrap">
        <div className="aj-tabs" role="tablist" aria-label="الفئة">
          {FILTERS.map((x) => (
            <button key={x.id} type="button" role="tab" aria-selected={f === x.id} className={f === x.id ? 'on' : ''} onClick={() => setF(x.id)}>
              {x.label}
            </button>
          ))}
          <span className="aj-tabs-count aj-muted">{list.length} سيارة</span>
        </div>

        {list.length > 0 ? (
          <div className="aj-grid" key={f}>
            {list.map((c) => <Card key={c.id} c={c} />)}
          </div>
        ) : (
          <div key={f}>
            <div className="aj-empty" data-reveal>
              <h2 className="aj-h3">ما فيه سيدان متوفرة بهالتواريخ</h2>
              <p className="aj-muted">هذي البدائل المتوفرة، من الأرخص للأغلى.</p>
            </div>
            <div className="aj-grid">
              {alts.map((c) => <Card key={c.id} c={c} />)}
            </div>
          </div>
        )}
      </div>
    </>
  )
}
