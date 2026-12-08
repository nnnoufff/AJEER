// Member 4 — office bookings: every booking by status, accept or reject requests.
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { img } from '../../demo/data.js'
import { fDate, num, OFFICE_REPORT_STATUS as REPORT_STATUS, STATUS } from '../../demo/logic.js'
import { Empty, Pill } from '../../ui/index.js'
import Deposit from './Deposit.jsx'
import Reputation from './Reputation.jsx'
import { receiveAndReview, useOffice } from './useOffice.js'

const TABS = [
  { id: 'requested', label: 'الطلبات', has: (b) => b.status === 'requested' },
  { id: 'upcoming', label: 'القادمة', has: (b) => b.status === 'contracted' },
  { id: 'active', label: 'النشطة', has: (b) => b.status === 'active' },
  { id: 'returned', label: 'المراجعة', has: (b) => b.status === 'returned' },
  { id: 'done', label: 'المنتهية', has: (b) => b.status === 'closed' || b.status === 'rejected' },
]

export default function Bookings() {
  const { office, bookings, accept, reject, receive, busy } = useOffice()
  const [picked, setTab] = useState(null)
  // Until the office picks a tab: the first one with bookings (in API mode they arrive after the first render).
  const tab = picked ?? TABS.find((t) => bookings.some(t.has))?.id ?? 'requested'
  const go = useNavigate()
  const list = bookings.filter(TABS.find((t) => t.id === tab).has)

  const action = (b) => {
    if (b.status === 'requested') return <div className="aj-btns"><button type="button" className="aj-btn aj-btn-sm aj-btn-ok" onClick={() => accept(b.id)}>قبول</button><button type="button" className="aj-btn aj-btn-sm aj-btn-danger" onClick={() => reject(b.id)}>رفض</button></div>
    if (b.status === 'active') return <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" disabled={busy === 'receive'} onClick={() => receiveAndReview(receive, b.id, go)}>{busy === 'receive' ? 'جاري الفحص…' : 'استلمت السيارة'}</button>
    if (b.report) return <Link to={`/office/review/${b.id}`} className="aj-btn aj-btn-sm aj-btn-ghost">{b.report.status === 'awaiting_office_review' ? 'راجع' : 'التقرير'}</Link>
    return null
  }

  return (
    <>
      <div className="aj-title-row"><h1 className="aj-h2">الحجوزات</h1></div>
      <div className="aj-tabs" role="tablist">
        {TABS.map((t) => {
          const n = bookings.filter(t.has).length
          return <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? 'on' : ''} onClick={() => setTab(t.id)}>{t.label} <span className="aj-muted">{n}</span></button>
        })}
      </div>

      {list.length ? (
        <div className="aj-card aj-card-flush">
          <table className="aj-table aj-otable">
            <thead><tr><th>الحجز</th><th>العميل</th><th>السيارة</th><th>المدة</th><th>المبلغ</th><th>الحالة</th><th><span className="aj-sr">إجراء</span></th></tr></thead>
            <tbody>
              {list.map((b) => {
                const st = b.report && b.status === 'returned' ? REPORT_STATUS[b.report.status] : STATUS[b.status]
                return (
                  <tr key={b.id}>
                    <td data-l="الحجز" className="num">{b.id}</td>
                    <td data-l="العميل"><b>{b.renter}</b><br /><span className="aj-muted aj-small" dir="ltr">{b.phone}</span><Reputation companyId={office.id} renterId={b.renterId} /></td>
                    <td data-l="السيارة"><span className="aj-tcar"><img src={img(b.carObj.photo, 120)} alt="" loading="lazy" />{b.carObj.name}</span></td>
                    <td data-l="المدة" className="num">{fDate(b.start)} – {fDate(b.end)}</td>
                    <td data-l="المبلغ" className="num">{num(b.rent)} ريال{b.status === 'requested' && <Deposit companyId={office.id} booking={b} />}</td>
                    <td data-l="الحالة"><Pill tone={st.tone}>{st.label}</Pill></td>
                    <td className="aj-tact">{action(b)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      ) : <Empty title="ما فيه حجوزات هنا" />}
    </>
  )
}
