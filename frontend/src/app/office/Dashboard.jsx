// Member 4 — office dashboard: what needs doing today (GET /companies/{id}/dashboard).
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { img } from '../../demo/data.js'
import { CAR_STATUS, days, fDate, fTime, num, OFFICE_REPORT_STATUS as REPORT_STATUS, sameDay, STATUS } from '../../demo/logic.js'
import { Empty, Icon, Pill } from '../../ui/index.js'
import Reputation from './Reputation.jsx'
import { receiveAndReview, useOffice } from './useOffice.js'

const endOfToday = () => { const d = new Date(); d.setHours(23, 59, 59, 999); return d }
const coins = (
  <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
    <ellipse cx="12" cy="6" rx="7" ry="3" /><path d="M5 6v4c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 10v4c0 1.7 3.1 3 7 3s7-1.3 7-3v-4M5 14v4c0 1.7 3.1 3 7 3s7-1.3 7-3v-4" />
  </svg>
)
const inArrow = (
  <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M20 12H8m5-5-5 5 5 5M4 5v14" /></svg>
)
const outArrow = (
  <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
)
export const dayWord = (n) => (n === 1 ? 'يوم' : n === 2 ? 'يومين' : n <= 10 ? `${n} أيام` : `${n} يوم`)
// Fleet ring colours, in CAR_STATUS order: available, rented, awaiting_review, maintenance.
export const RING = { available: '#4a2618', rented: '#d8b48c', awaiting_review: '#d9d2cb', maintenance: '#d99a2b' }

export function BookingRow({ b, sub, children }) {
  return (
    <li className="aj-brow">
      <img src={img(b.carObj.photo, 200)} alt="" loading="lazy" />
      <div className="aj-brow-t">
        <b>{b.renter}</b>
        <span className="aj-muted aj-small">{b.carObj.name} · {b.carObj.plate}</span>
        {sub && <span className="aj-small">{sub}</span>}
      </div>
      <div className="aj-brow-a">{children}</div>
    </li>
  )
}

export function Kpi({ icon, label, value, unit, foot }) {
  return (
    <div className="aj-kpi">
      <div className="aj-kpi-h"><span>{label}</span>{icon}</div>
      <p className="aj-kpi-v"><b>{value}</b>{unit && <span>{unit}</span>}</p>
      {foot && <p className="aj-kpi-f">{foot}</p>}
    </div>
  )
}

function FleetRing({ cars }) {
  const rows = Object.keys(CAR_STATUS).map((k) => ({ k, n: cars.filter((c) => c.status === k).length }))
  const total = cars.length
  let at = 0
  const stops = total ? rows.filter((r) => r.n).map((r) => {
    const from = at
    at += (r.n / total) * 360
    return `${RING[r.k]} ${from}deg ${at}deg`
  }).join(', ') : '#eee 0deg 360deg'
  return (
    <section className="aj-card aj-ocard">
      <div className="aj-ocard-h"><h2 className="aj-h4">حالة الأسطول</h2>{Icon.car}</div>
      <div className="aj-fring">
        <ul className="aj-fring-legend">
          {rows.map((r) => (
            <li key={r.k}>
              <span className="sq" style={{ background: RING[r.k] }} />
              <span>{CAR_STATUS[r.k].label}</span>
              <b>{r.n}</b>
              <span className="aj-muted">({total ? Math.round((r.n / total) * 100) : 0}%)</span>
            </li>
          ))}
        </ul>
        <div className="aj-fring-donut" style={{ background: `conic-gradient(${stops})` }} role="img" aria-label={`${total} مركبة`}>
          <span><b>{total}</b>مركبة</span>
        </div>
      </div>
    </section>
  )
}

const TABS = [
  { id: 'all', label: 'الكل', has: (b) => ['requested', 'contracted', 'active'].includes(b.status) || b.report?.status === 'awaiting_office_review' },
  { id: 'requested', label: 'بانتظار قبولك', has: (b) => b.status === 'requested' },
  { id: 'contracted', label: 'مقبولة (قبل الاستلام)', has: (b) => b.status === 'contracted' },
  { id: 'active', label: 'مع العميل', has: (b) => b.status === 'active' },
]

export default function Dashboard() {
  const { office, cars, bookings, income, accept, reject, receive, busy, extensions = [], approveExtension, rejectExtension } = useOffice()
  const go = useNavigate()
  const [tab, setTab] = useState('all')
  const pickups = bookings.filter((b) => b.status === 'contracted' && sameDay(b.start))
  // Due today (or late), or already sent back by the renter before the booked day (an early return).
  const returns = bookings.filter((b) => b.status === 'active' && (new Date(b.end) <= endOfToday() || b.returnSubmitted))
  const requests = bookings.filter((b) => b.status === 'requested')
  const review = bookings.filter((b) => ['awaiting_office_review', 'disputed'].includes(b.report?.status))
  // API mode: the gateway's sum of this month's payments (the office agent says the same number). Demo: the demo store.
  const month = income ? income.total_paid_sar : bookings.filter((b) => b.paid && b.status !== 'rejected' && new Date(b.start).getMonth() === new Date().getMonth()).reduce((s, b) => s + b.rent, 0)
  const list = bookings.filter(TABS.find((t) => t.id === tab).has).sort((a, b) => new Date(a.start) - new Date(b.start))

  const action = (b) => {
    if (b.status === 'requested') {
      return (
        <div className="aj-btns">
          <button type="button" className="aj-btn aj-btn-sm aj-btn-ok" onClick={() => accept(b.id)}>قبول</button>
          <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" onClick={() => reject(b.id)}>رفض</button>
        </div>
      )
    }
    if (b.status === 'active') return <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" disabled={busy === 'receive'} onClick={() => receiveAndReview(receive, b.id, go)}>{busy === 'receive' ? 'جاري الفحص…' : 'استلمت السيارة'}</button>
    if (b.report) return <Link to={`/office/review/${b.id}`} className="aj-btn aj-btn-sm aj-btn-ghost">راجع</Link>
    return null
  }

  return (
    <>
      <div className="aj-ohead">
        <p className="aj-muted">{new Date().getHours() < 12 ? 'صباح الخير،' : 'مساء الخير،'}</p>
        <h1 className="aj-ohead-t">لوحة عمليات الأسطول</h1>
        <p className="aj-muted aj-small">{office.name}</p>
      </div>

      <div className="aj-odash">
        <div className="aj-odash-main">
          <div className="aj-kpis">
            <Kpi icon={coins} label="الإيرادات الشهرية" value={num(month)} unit="ريال"
              foot={income?.payments != null ? `${num(income.payments)} دفعة هذا الشهر` : 'هذا الشهر'} />
            <Kpi icon={Icon.calendar} label="طلبات الحجز" value={requests.length + extensions.length}
              foot={extensions.length ? `منها ${extensions.length} تمديد` : 'بانتظار ردّك'} />
            <Kpi icon={inArrow} label="استلام اليوم" value={pickups.length} foot="مركبة" />
            <Kpi icon={outArrow} label="إرجاع اليوم" value={returns.length} foot="مركبة" />
          </div>

          <section className="aj-card aj-ocard">
            <div className="aj-ocard-h">
              <h2 className="aj-h4">الحجوزات الحالية</h2>{Icon.calendar}
              <Link to="/office/bookings" className="aj-btn aj-btn-sm aj-btn-ink aj-ocard-cta">كل الحجوزات</Link>
            </div>
            <div className="aj-tabs aj-otabs-in" role="tablist">
              {TABS.map((t) => (
                <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? 'on' : ''} onClick={() => setTab(t.id)}>
                  {t.label} ({bookings.filter(t.has).length})
                </button>
              ))}
            </div>
            {list.length ? (
              <div className="aj-table-wrap">
                <table className="aj-table aj-otable aj-dtable">
                  <thead><tr><th>رقم الحجز</th><th>العميل</th><th>المركبة</th><th>فترة التأجير</th><th>الحالة</th><th><span className="aj-sr">الإجراءات</span></th></tr></thead>
                  <tbody>
                    {list.slice(0, 8).map((b) => {
                      const st = b.report && b.status === 'returned' ? REPORT_STATUS[b.report.status] : STATUS[b.status]
                      const n = days(b.start, b.end)
                      return (
                        <tr key={b.id}>
                          <td data-l="رقم الحجز" className="num aj-nw">{b.id}</td>
                          <td data-l="العميل"><span className="aj-tuser">{Icon.user}{b.renter}</span><Reputation companyId={office.id} renterId={b.renterId} /></td>
                          <td data-l="المركبة"><span className="aj-tcar"><img src={img(b.carObj.photo, 160)} alt="" loading="lazy" />{b.carObj.name}</span></td>
                          <td data-l="فترة التأجير" className="num"><span className="aj-nw">{fDate(b.start)} – {fDate(b.end)}</span><br /><span className="aj-muted aj-small">({dayWord(n)})</span></td>
                          <td data-l="الحالة"><Pill tone={st.tone}>{st.label}</Pill></td>
                          <td className="aj-tact">{action(b)}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            ) : <p className="aj-muted aj-none">ما فيه حجوزات هنا</p>}
          </section>

          {extensions.length > 0 && (
            <section className="aj-card aj-ocard">
              <div className="aj-ocard-h"><h2 className="aj-h4">طلبات التمديد</h2>{Icon.clock}</div>
              <ul className="aj-blist">
                {extensions.map((e) => {
                  const b = bookings.find((x) => x.id === e.rental_id)
                  if (!b) return null
                  return (
                    <BookingRow key={e.extension_id} b={b} sub={`${dayWord(e.days)} · الإرجاع الجديد ${fDate(e.new_end_at)} ${fTime(e.new_end_at)} · ${num(e.amount_sar)} ريال مدفوعة`}>
                      <button type="button" className="aj-btn aj-btn-sm aj-btn-ok" disabled={busy === 'extension'} onClick={() => approveExtension(e.extension_id)}>وافق</button>
                      <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" disabled={busy === 'extension'} onClick={() => rejectExtension(e.extension_id)}>رفض</button>
                    </BookingRow>
                  )
                })}
              </ul>
            </section>
          )}
        </div>

        <div className="aj-odash-side">
          <FleetRing cars={cars} />

          <section className="aj-card aj-ocard">
            <div className="aj-ocard-h"><h2 className="aj-h4">حركة اليوم</h2>{Icon.calendar}</div>
            <div className="aj-move"><span>{Icon.car}<b>الاستلام</b></span><span><b>{pickups.length}</b> مركبة</span></div>
            <ul className="aj-blist aj-move-list">
              {pickups.map((b) => <BookingRow key={b.id} b={b} sub={`الاستلام ${fTime(b.start)}`}><Pill tone="ok">مؤكد</Pill></BookingRow>)}
            </ul>
            <div className="aj-move"><span>{Icon.swap}<b>الإرجاع</b></span><span><b>{returns.length}</b> مركبة</span></div>
            <ul className="aj-blist aj-move-list">
              {returns.map((b) => {
                const late = new Date(b.end) < new Date()
                const early = new Date(b.end) - Date.now() >= 86400000 // sent back a day or more before the booked time
                return (
                  <BookingRow key={b.id} b={b} sub={<>
                    الموعد {early ? fDate(b.end) : fTime(b.end)} {late && <Pill tone="bad">متأخرة</Pill>} {early && <Pill tone="info">إرجاع مبكر</Pill>} {b.returnSubmitted && <Pill tone="ok">العميل صوّر الإرجاع</Pill>}
                  </>}>
                    <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" disabled={busy === 'receive'} onClick={() => receiveAndReview(receive, b.id, go)}>{busy === 'receive' ? 'جاري الفحص…' : 'استلمت السيارة'}</button>
                  </BookingRow>
                )
              })}
            </ul>
          </section>

          <section className="aj-card aj-ocard">
            <div className="aj-ocard-h"><h2 className="aj-h4">بانتظار مراجعتك</h2>{Icon.shield}</div>
            {review.length ? (
              <ul className="aj-blist">
                {review.map((b) => {
                  const n = b.report.damages.filter((d) => d.state !== 'pre_existing').length
                  return (
                    <BookingRow key={b.id} b={b} sub={b.report.status === 'disputed' ? 'اعتراض من العميل' : `${n} ${n === 1 ? 'ملاحظة' : 'ملاحظات'}`}>
                      <Link to={`/office/review/${b.id}`} className="aj-btn aj-btn-sm aj-btn-ink">راجع</Link>
                    </BookingRow>
                  )
                })}
              </ul>
            ) : <Empty title="كل شي مراجع" />}
          </section>
        </div>
      </div>
    </>
  )
}
