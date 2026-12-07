// Member 4 — office dashboard: what needs doing today (GET /companies/{id}/dashboard).
import { Link, useNavigate } from 'react-router-dom'
import { img } from '../../demo/data.js'
import { CAR_STATUS, fDate, fLong, fTime, num, sameDay } from '../../demo/logic.js'
import { Empty, Icon, Pill, Stat } from '../../ui/index.js'
import { receiveAndReview, useOffice } from './useOffice.js'

const endOfToday = () => { const d = new Date(); d.setHours(23, 59, 59, 999); return d }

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

export default function Dashboard() {
  const { session, cars, bookings, income, accept, reject, receive, busy, extensions = [], approveExtension, rejectExtension } = useOffice()
  const go = useNavigate()
  const pickups = bookings.filter((b) => b.status === 'contracted' && sameDay(b.start))
  // Due today (or late), or already sent back by the renter before the booked day (an early return).
  const returns = bookings.filter((b) => b.status === 'active' && (new Date(b.end) <= endOfToday() || b.returnSubmitted))
  const requests = bookings.filter((b) => b.status === 'requested')
  const review = bookings.filter((b) => ['awaiting_office_review', 'disputed'].includes(b.report?.status))
  const fleet = Object.keys(CAR_STATUS).map((k) => ({ k, n: cars.filter((c) => c.status === k).length }))
  const used = cars.length ? Math.round((fleet.find((f) => f.k === 'rented').n / cars.length) * 100) : 0
  // API mode: the gateway's sum of this month's payments (the office agent says the same number). Demo: the demo store.
  const month = income ? income.total_paid_sar : bookings.filter((b) => b.paid && b.status !== 'rejected' && new Date(b.start).getMonth() === new Date().getMonth()).reduce((s, b) => s + b.rent, 0)

  const hour = new Date().getHours()
  return (
    <>
      <div className="aj-title-row">
        <div>
          <p className="aj-eyebrow">{fLong(new Date().toISOString())}</p>
          <h1 className="aj-h2">{hour < 12 ? 'صباح الخير' : 'مساء الخير'}، {session.name}</h1>
        </div>
        <Link to="/office/fleet" className="aj-btn aj-btn-ghost">{Icon.plus} أضف سيارة</Link>
      </div>

      <div className="aj-stats">
        <Stat label="تطلع اليوم" value={pickups.length} icon={Icon.key} />
        <Stat label="ترجع اليوم" value={returns.length} icon={Icon.clock} />
        <Stat label="طلبات جديدة" value={requests.length + extensions.length} icon={Icon.list} tone={requests.length + extensions.length ? 'warn' : ''} />
        <Stat label="دخل الشهر" value={num(month)} hint="ريال" icon={Icon.gauge} />
      </div>

      <div className="aj-dash">
        <div className="aj-dash-col">
          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">طلبات الحجز</h2><Link to="/office/bookings" className="aj-small aj-muted">الكل</Link></div>
            {requests.length ? (
              <ul className="aj-blist">
                {requests.map((b) => (
                  <BookingRow key={b.id} b={b} sub={`${fDate(b.start)} – ${fDate(b.end)} · ${num(b.rent)} ريال مدفوعة`}>
                    <button type="button" className="aj-btn aj-btn-sm aj-btn-ok" onClick={() => accept(b.id)}>قبول</button>
                    <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" onClick={() => reject(b.id)}>رفض</button>
                  </BookingRow>
                ))}
              </ul>
            ) : <p className="aj-muted aj-none">ما فيه طلبات جديدة</p>}
          </section>

          {extensions.length > 0 && (
            <section className="aj-card">
              <div className="aj-card-h"><h2 className="aj-h4">طلبات التمديد</h2></div>
              <ul className="aj-blist">
                {extensions.map((e) => {
                  const b = bookings.find((x) => x.id === e.rental_id)
                  if (!b) return null
                  return (
                    <BookingRow key={e.extension_id} b={b} sub={`${e.days === 1 ? 'يوم' : e.days === 2 ? 'يومين' : `${e.days} أيام`} · الإرجاع الجديد ${fDate(e.new_end_at)} ${fTime(e.new_end_at)} · ${num(e.amount_sar)} ريال مدفوعة`}>
                      <button type="button" className="aj-btn aj-btn-sm aj-btn-ok" disabled={busy === 'extension'} onClick={() => approveExtension(e.extension_id)}>وافق</button>
                      <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" disabled={busy === 'extension'} onClick={() => rejectExtension(e.extension_id)}>رفض</button>
                    </BookingRow>
                  )
                })}
              </ul>
            </section>
          )}

          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">ترجع اليوم</h2></div>
            {returns.length ? (
              <ul className="aj-blist">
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
            ) : <p className="aj-muted aj-none">ما فيه سيارات راجعة اليوم</p>}
          </section>

          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">تطلع اليوم</h2></div>
            {pickups.length ? (
              <ul className="aj-blist">
                {pickups.map((b) => (
                  <BookingRow key={b.id} b={b} sub={`الاستلام ${fTime(b.start)} · العميل يصوّر السيارة من جواله`}>
                    <Pill tone="ok">مؤكد</Pill>
                  </BookingRow>
                ))}
              </ul>
            ) : <p className="aj-muted aj-none">ما فيه استلام اليوم</p>}
          </section>
        </div>

        <div className="aj-dash-col">
          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">الأسطول</h2><span className="aj-muted aj-small">{used}٪ مؤجرة</span></div>
            <div className="aj-fleetbar" aria-hidden="true">
              {fleet.filter((f) => f.n).map((f) => <span key={f.k} className={`t-${f.k}`} style={{ flex: f.n }} />)}
            </div>
            <ul className="aj-fleet-legend">
              {fleet.map((f) => <li key={f.k}><span className={`dot t-${f.k}`} />{CAR_STATUS[f.k].label}<b>{f.n}</b></li>)}
            </ul>
          </section>

          <section className="aj-card">
            <div className="aj-card-h"><h2 className="aj-h4">بانتظار مراجعتك</h2></div>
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
