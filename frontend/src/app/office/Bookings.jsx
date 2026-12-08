// Member 4 — office bookings: every booking by status, accept or reject requests.
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { img } from '../../demo/data.js'
import { days, fDate, num, OFFICE_REPORT_STATUS as REPORT_STATUS, STATUS } from '../../demo/logic.js'
import { Empty, Icon, Pill } from '../../ui/index.js'
import { dayWord, Kpi } from './Dashboard.jsx'
import Deposit from './Deposit.jsx'
import Reputation from './Reputation.jsx'
import { receiveAndReview, useOffice } from './useOffice.js'

const TABS = [
  { id: 'requested', label: 'الطلبات', has: (b) => b.status === 'requested' },
  { id: 'upcoming', label: 'القادمة', has: (b) => b.status === 'contracted' },
  { id: 'active', label: 'النشطة', has: (b) => b.status === 'active' },
  { id: 'returned', label: 'المراجعة', has: (b) => b.status === 'returned' },
  { id: 'done', label: 'المنتهية', has: (b) => ['closed', 'rejected', 'cancelled'].includes(b.status) },
]
// Why the office cancels an accepted booking before pickup (kept in the audit log; the renter is refunded in full).
const CANCEL_REASONS = ['السيارة تعطلت أو دخلت الصيانة', 'العميل ما حضر للاستلام', 'العميل طلب الإلغاء', 'العميل ما استوفى شروط الاستئجار']

export default function Bookings() {
  const { office, bookings, accept, reject, receive, busy, officeCancel } = useOffice()
  const [picked, setTab] = useState(null)
  const [cancelling, setCancelling] = useState(null) // { id, reason }
  // Until the office picks a tab: the first one with bookings (in API mode they arrive after the first render).
  const tab = picked ?? TABS.find((t) => bookings.some(t.has))?.id ?? 'requested'
  const go = useNavigate()
  const list = bookings.filter(TABS.find((t) => t.id === tab).has)

  const action = (b) => {
    if (b.status === 'requested') return <div className="aj-btns"><button type="button" className="aj-btn aj-btn-sm aj-btn-ok" onClick={() => accept(b.id)}>قبول</button><button type="button" className="aj-btn aj-btn-sm aj-btn-danger" onClick={() => reject(b.id)}>رفض</button></div>
    if (b.status === 'contracted' && officeCancel) {
      if (cancelling?.id !== b.id) return <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setCancelling({ id: b.id, reason: CANCEL_REASONS[0] })}>إلغاء الحجز</button>
      return (
        <div className="aj-cancel">
          <label className="aj-sr" htmlFor={`why-${b.id}`}>سبب الإلغاء</label>
          <select id={`why-${b.id}`} className="aj-input" value={cancelling.reason} onChange={(e) => setCancelling({ ...cancelling, reason: e.target.value })}>
            {CANCEL_REASONS.map((r) => <option key={r}>{r}</option>)}
          </select>
          <div className="aj-btns">
            <button type="button" className="aj-btn aj-btn-sm aj-btn-danger" disabled={busy === 'cancel'} onClick={() => officeCancel(b.id, cancelling.reason).then(() => setCancelling(null), () => {})}>تأكيد الإلغاء والاسترداد</button>
            <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setCancelling(null)}>تراجع</button>
          </div>
        </div>
      )
    }
    if (b.status === 'active') return <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" disabled={busy === 'receive'} onClick={() => receiveAndReview(receive, b.id, go)}>{busy === 'receive' ? 'جاري الفحص…' : 'استلمت السيارة'}</button>
    if (b.report) return <Link to={`/office/review/${b.id}`} className="aj-btn aj-btn-sm aj-btn-ghost">{b.report.status === 'awaiting_office_review' ? 'راجع' : 'التقرير'}</Link>
    return null
  }

  const count = (id) => bookings.filter(TABS.find((t) => t.id === id).has).length

  return (
    <>
      <div className="aj-ohead">
        <p className="aj-muted">إدارة الحجوزات</p>
        <h1 className="aj-ohead-t">الحجوزات</h1>
        <p className="aj-muted aj-small">{office.name} · {num(bookings.length)} حجز</p>
      </div>

      <div className="aj-kpis aj-okpis">
        <Kpi icon={Icon.list} label="طلبات جديدة" value={count('requested')} foot="بانتظار ردّك" />
        <Kpi icon={Icon.calendar} label="القادمة" value={count('upcoming')} foot="مؤكدة، ما استلمت" />
        <Kpi icon={Icon.key} label="النشطة" value={count('active')} foot="عند العملاء الحين" />
        <Kpi icon={Icon.shield} label="المراجعة" value={count('returned')} foot="رجعت وتنتظر التقرير" />
      </div>

      <section className="aj-card aj-ocard">
        <div className="aj-ocard-h"><h2 className="aj-h4">كل الحجوزات</h2>{Icon.calendar}</div>
        <div className="aj-tabs aj-otabs-in" role="tablist">
          {TABS.map((t) => (
            <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? 'on' : ''} onClick={() => setTab(t.id)}>
              {t.label} ({count(t.id)})
            </button>
          ))}
        </div>

        {list.length ? (
          <div className="aj-table-wrap">
            <table className="aj-table aj-otable aj-dtable">
              <thead><tr><th>رقم الحجز</th><th>العميل</th><th>المركبة</th><th>فترة التأجير</th><th>المبلغ</th><th>الحالة</th><th><span className="aj-sr">الإجراءات</span></th></tr></thead>
              <tbody>
                {list.map((b) => {
                  const st = b.report && b.status === 'returned' ? REPORT_STATUS[b.report.status] : STATUS[b.status]
                  return (
                    <tr key={b.id}>
                      <td data-l="رقم الحجز" className="num aj-nw">{b.id}</td>
                      <td data-l="العميل"><span className="aj-tuser">{Icon.user}<span><b>{b.renter}</b>{b.phone && <><br /><span className="aj-muted aj-small" dir="ltr">{b.phone}</span></>}<Reputation companyId={office.id} renterId={b.renterId} /></span></span></td>
                      <td data-l="المركبة"><span className="aj-tcar"><img src={img(b.carObj.photo, 160)} alt="" loading="lazy" />{b.carObj.name}</span></td>
                      <td data-l="فترة التأجير" className="num"><span className="aj-nw">{fDate(b.start)} – {fDate(b.end)}</span><br /><span className="aj-muted aj-small">({dayWord(days(b.start, b.end))})</span></td>
                      <td data-l="المبلغ" className="num aj-nw">{num(b.rent)} ريال{b.status === 'requested' && <Deposit companyId={office.id} booking={b} />}</td>
                      <td data-l="الحالة"><Pill tone={st.tone}>{st.label}</Pill></td>
                      <td className="aj-tact">{action(b)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : <Empty title="ما فيه حجوزات هنا" />}
      </section>
    </>
  )
}
