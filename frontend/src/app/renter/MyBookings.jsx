// Member 4 — the renter's bookings, with one clear next step per booking.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Empty, Pill, Progress } from '../../ui/index.js'
import { img } from '../../demo/data.js'
import { fRange, JOURNEY, journeyStep, num, officeOf, reportOf, REPORT_STATUS, sar, STATUS } from '../../demo/logic.js'
import { useDemo } from '../../demo/store.jsx'
import '../pages.css'

const TABS = [['now', 'الحالية'], ['past', 'السابقة']]

function next(b) {
  if (b.status === 'contracted') return { to: `/pickup/${b.id}`, label: 'ابدأ الاستلام' }
  if (b.status === 'active') return b.returnSubmitted ? null : { to: `/return/${b.id}`, label: 'ابدأ الإرجاع' }
  if (b.report?.status === 'awaiting_renter') return { to: `/report/${b.id}`, label: 'شوف التقرير وادفع' }
  if (b.report && b.status === 'closed') return { to: `/report/${b.id}`, label: 'التقرير', ghost: true }
  return null
}

function note(b) {
  if (b.status === 'requested') return 'بانتظار موافقة المكتب'
  if (b.status === 'rejected') return 'رفض المكتب الطلب، ورجع لك المبلغ'
  if (b.status === 'active' && b.returnSubmitted) return 'سلّم المفتاح لموظف المكتب'
  if (b.report?.status === 'awaiting_office_review') return 'المكتب يراجع السيارة'
  if (b.report?.status === 'disputed') return 'المكتب يراجع اعتراضك'
  return null
}

export default function MyBookings() {
  const { bookings, cars, session } = useDemo()
  const [tab, setTab] = useState('now')
  const mine = bookings.filter((b) => b.renterId === (session?.id ?? 'U-002'))
  const isPast = (b) => b.status === 'closed' || b.status === 'rejected'
  const list = mine.filter((b) => (tab === 'past' ? isPast(b) : !isPast(b)))

  return (
    <div className="aj-wrap aj-section aj-mid">
      <h1 className="aj-h2">حجوزاتي</h1>
      <div className="aj-tabs" role="tablist">
        {TABS.map(([v, l]) => (
          <button key={v} type="button" role="tab" aria-selected={tab === v} className={tab === v ? 'on' : ''} onClick={() => setTab(v)}>{l}</button>
        ))}
      </div>
      {list.length === 0 && <Empty title="ما عندك حجوزات هنا" action={<Link to="/search" className="aj-btn aj-btn-ink">ابحث عن سيارة</Link>} />}
      <div className="aj-blist">
        {list.map((b) => {
          const car = cars.find((c) => c.id === b.car)
          const office = officeOf(car.office)
          const n = next(b)
          const msg = note(b)
          const rep = b.report && reportOf(b)
          const st = b.report && b.report.status !== 'closed' ? REPORT_STATUS[b.report.status] : STATUS[b.status]
          return (
            <article key={b.id} className="aj-bcard">
              <img src={img(car.photo, 400)} alt="" className="aj-bcard-img" />
              <div className="aj-bcard-main">
                <div className="aj-bcard-top">
                  <div>
                    <h2 className="aj-h4">{car.name} {car.year}</h2>
                    <p className="aj-muted aj-small">{office.name} · {fRange(b.start, b.end)} · {b.id}</p>
                  </div>
                  <Pill tone={st.tone}>{st.label}</Pill>
                </div>
                {!isPast(b) && <Progress steps={JOURNEY} at={journeyStep(b)} />}
                <div className="aj-bcard-foot">
                  <span className="aj-muted aj-small">{msg ?? (rep ? `المبلغ ${sar(rep.total)}` : b.total ? `المدفوع ${num(b.total)} ريال` : '')}</span>
                  {n && <Link to={n.to} className={`aj-btn aj-btn-sm ${n.ghost ? 'aj-btn-ghost' : 'aj-btn-ink'}`}>{n.label}</Link>}
                </div>
              </div>
            </article>
          )
        })}
      </div>
    </div>
  )
}
