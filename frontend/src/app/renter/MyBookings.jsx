// Member 4 — the renter's bookings, with one clear next step per booking.
// Demo mode: the demo store. API mode (VITE_DEMO=false): GET /me/rentals, and the return report once the car is back.
// A booking waiting for the office can be cancelled (full refund); after acceptance the office handles it.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Empty, Icon, Pill, Progress } from '../../ui/index.js'
import { img } from '../../demo/data.js'
import { fRange, JOURNEY, journeyStep, num, officeOf, reportOf, REPORT_STATUS, sar, STATUS } from '../../demo/logic.js'
import { useDemo } from '../../demo/store.jsx'
import { config } from '../../api/config.js'
import { cancelRental, getReport, myRentals } from '../../api/gateway.js'
import '../pages.css'

const TABS = [['now', 'الحالية'], ['past', 'السابقة']]
const isPast = (b) => ['closed', 'rejected', 'cancelled'].includes(b.status)

function next(b) {
  if (b.status === 'contracted') return { to: `/pickup/${b.id}`, label: 'ابدأ الاستلام' }
  if (b.status === 'active') return b.returnSubmitted ? null : { to: `/return/${b.id}`, label: 'ابدأ الإرجاع' }
  if (b.report?.status === 'awaiting_renter') return { to: `/report/${b.id}`, label: 'شوف التقرير وادفع' }
  if (b.report && b.status === 'closed') return { to: `/report/${b.id}`, label: 'التقرير', ghost: true }
  return null
}

function note(b) {
  if (b.status === 'requested') return 'بانتظار موافقة المكتب · تقدر تلغي مجاناً قبل القبول'
  if (b.status === 'rejected') return 'رفض المكتب الطلب، ورجع لك المبلغ'
  if (b.status === 'cancelled') return 'ألغيت الطلب، ورجع لك المبلغ'
  if (b.status === 'active' && b.returnSubmitted) return 'سلّم المفتاح لموظف المكتب'
  if (b.report?.status === 'awaiting_office_review') return 'المكتب يراجع السيارة'
  if (b.report?.status === 'disputed') return 'المكتب يراجع اعتراضك'
  return null
}

// One shape for both sources: { id, status, start, end, carName, officeName, photo, total, report, returnSubmitted, amount }
function useDemoBookings() {
  const { bookings, cars, session, cancel } = useDemo()
  const list = bookings.filter((b) => b.renterId === (session?.id ?? 'U-002')).map((b) => {
    const car = cars.find((c) => c.id === b.car)
    const rep = b.report && reportOf(b)
    return { ...b, carName: `${car.name} ${car.year}`, officeName: officeOf(car.office).name, photo: car.photo, amount: rep?.total }
  })
  return { list, loading: false, error: null, cancel: async (id) => cancel(id) }
}

function useApiBookings(toast) {
  const [s, setS] = useState({ list: [], loading: true, error: null })
  const load = useCallback(async () => {
    try {
      const { rentals } = await myRentals()
      const reports = await Promise.all(rentals.map((r) => (['returned', 'closed'].includes(r.status) ? getReport(r.rental_id).catch(() => null) : null)))
      setS({ loading: false, error: null, list: rentals.map((r, i) => ({
        id: r.rental_id, status: r.status, start: r.start_at, end: r.end_at, total: r.total_sar,
        carName: `${r.car_make} ${r.car_model} ${r.car_year}`, officeName: r.company_name, photo: null,
        returnSubmitted: r.odometer_km != null, report: reports[i], amount: reports[i]?.renter_total_sar,
      })) })
    } catch (error) {
      setS((x) => ({ ...x, loading: false, error }))
    }
  }, [])
  useEffect(() => { load() }, [load])
  const cancel = async (id) => {
    try {
      await cancelRental(id)
      toast('ألغيت الطلب، ويرجع لك المبلغ كامل')
    } catch (e) {
      toast(e?.code === 'invalid_transition' ? 'المكتب قبل الطلب. الإلغاء الحين يكون عن طريق المكتب.' : 'ما تم الإلغاء. حاول مرة ثانية.')
    }
    await load()
  }
  return { ...s, cancel }
}

export default function MyBookings() {
  const { toast, session } = useDemo()
  // Hooks are called the same way every render: the source is fixed by the build (VITE_DEMO).
  const src = config.demo ? useDemoBookings() : useApiBookings(toast) // eslint-disable-line react-hooks/rules-of-hooks
  const [tab, setTab] = useState('now')
  const [asking, setAsking] = useState(null) // the booking whose cancel button was pressed once
  const list = src.list.filter((b) => (tab === 'past' ? isPast(b) : !isPast(b)))

  if (!config.demo && session?.role !== 'renter') {
    return <div className="aj-wrap aj-section aj-mid"><Empty title="سجّل دخولك عشان تشوف حجوزاتك" action={<Link to="/login?next=%2Fmy%2Fbookings" className="aj-btn aj-btn-ink">تسجيل الدخول</Link>} /></div>
  }

  return (
    <div className="aj-wrap aj-section aj-mid">
      <h1 className="aj-h2">حجوزاتي</h1>
      <div className="aj-tabs" role="tablist">
        {TABS.map(([v, l]) => (
          <button key={v} type="button" role="tab" aria-selected={tab === v} className={tab === v ? 'on' : ''} onClick={() => setTab(v)}>{l}</button>
        ))}
      </div>
      {src.loading && <p className="aj-muted" role="status">جاري التحميل…</p>}
      {src.error && <p className="aj-auth-error" role="alert">تعذّر تحميل حجوزاتك. حاول مرة ثانية.</p>}
      {!src.loading && !src.error && list.length === 0 && <Empty title="ما عندك حجوزات هنا" action={<Link to="/search" className="aj-btn aj-btn-ink">ابحث عن سيارة</Link>} />}
      <div className="aj-blist">
        {list.map((b) => {
          const n = next(b)
          const msg = note(b)
          const st = b.report && b.report.status !== 'closed' ? REPORT_STATUS[b.report.status] : STATUS[b.status]
          return (
            <article key={b.id} className="aj-bcard">
              {b.photo ? <img src={img(b.photo, 400)} alt="" className="aj-bcard-img" /> : <span className="aj-bcard-img aj-noimg" aria-hidden="true">{Icon.car}</span>}
              <div className="aj-bcard-main">
                <div className="aj-bcard-top">
                  <div>
                    <h2 className="aj-h4">{b.carName}</h2>
                    <p className="aj-muted aj-small">{b.officeName} · {fRange(b.start, b.end)} · رقم الحجز {b.id}</p>
                  </div>
                  <Pill tone={st.tone}>{st.label}</Pill>
                </div>
                {!isPast(b) && <Progress steps={JOURNEY} at={journeyStep(b)} />}
                <div className="aj-bcard-foot">
                  <span className="aj-muted aj-small">{msg ?? (b.amount != null ? `المبلغ ${sar(b.amount)}` : b.total ? `المدفوع ${num(b.total)} ريال` : '')}</span>
                  <div className="aj-btns">
                    {['contracted', 'active'].includes(b.status) && <Link to={`/chat/${b.id}`} className="aj-btn aj-btn-sm aj-btn-ghost">اسأل أجير</Link>}
                    {b.status === 'requested' && (asking === b.id ? (
                      <>
                        <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" onClick={() => { setAsking(null); src.cancel(b.id) }}>تأكيد الإلغاء</button>
                        <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setAsking(null)}>تراجع</button>
                      </>
                    ) : (
                      <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setAsking(b.id)}>إلغاء الطلب</button>
                    ))}
                    {n && <Link to={n.to} className={`aj-btn aj-btn-sm ${n.ghost ? 'aj-btn-ghost' : 'aj-btn-ink'}`}>{n.label}</Link>}
                  </div>
                </div>
              </div>
            </article>
          )
        })}
      </div>
    </div>
  )
}
