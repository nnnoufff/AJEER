// Member 4 — the renter's bookings, with one clear next step per booking.
// Demo mode: the demo store. API mode (VITE_DEMO=false): GET /me/rentals, and the return report once the car is back.
// A booking waiting for the office can be cancelled (full refund); after acceptance the office handles it.
// API mode: an accepted or active booking can ask for more days (TGA 4801 Art. 34): paid now, the office approves,
// a rejected or withdrawn request is refunded.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Empty, Icon, Pill, Progress } from '../../ui/index.js'
import { img } from '../../demo/data.js'
import { fRange, JOURNEY, journeyStep, num, officeOf, reportOf, REPORT_STATUS, sar, STATUS } from '../../demo/logic.js'
import { useDemo } from '../../demo/store.jsx'
import { config, getToken, onPing } from '../../api/config.js'
import { cancelExtension, cancelRental, getReport, listExtensions, myRentals, requestExtension } from '../../api/gateway.js'
import { officeCovers } from '../carPhoto.js'
import '../pages.css'

const TABS = [['now', 'الحالية'], ['past', 'السابقة']]
const isPast = (b) => ['closed', 'rejected', 'cancelled'].includes(b.status)

// The pickup opens on the booking's start day (the gateway refuses it earlier).
const pickupDay = (b) => new Date(b.start).toLocaleDateString('en-CA', { timeZone: 'Asia/Riyadh' })
const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Riyadh' })
// Most current first: the car with the renter, then the next pickup, then requests waiting for the office.
const RANK = { active: 0, returned: 1, contracted: 2, requested: 3 }
const byNow = (a, b) => (RANK[a.status] ?? 4) - (RANK[b.status] ?? 4) || new Date(a.start) - new Date(b.start)

function next(b) {
  if (b.status === 'contracted') return pickupDay(b) <= today() ? { to: `/pickup/${b.id}`, label: 'ابدأ الاستلام' } : null
  if (b.status === 'active') return b.returnSubmitted ? null : { to: `/return/${b.id}`, label: daysLeft(b) > 0 ? 'إرجاع مبكر' : 'ابدأ الإرجاع' }
  if (b.report?.status === 'awaiting_renter') return { to: `/report/${b.id}`, label: 'شوف التقرير وادفع' }
  if (b.report && b.status === 'closed') return { to: `/report/${b.id}`, label: 'التقرير', ghost: true }
  return null
}

const EXT_ERRORS = {
  car_unavailable: 'السيارة محجوزة لعميل ثاني بعد حجزك، فما يمديك تمدد هالمدة.',
  too_late_to_extend: 'فات وقت طلب التمديد حسب شروط المكتب. كلّم المكتب.',
  extension_pending: 'عندك طلب تمديد ينتظر المكتب.',
  not_in_contract: 'المكتب ما حدد سعر التمديد في شروطه. كلّم المكتب.',
  not_extendable: 'هالحجز ما يقبل تمديد.',
}
const dayWord = (n) => (n === 1 ? 'يوم' : n === 2 ? 'يومين' : n <= 10 ? `${n} أيام` : `${n} يوم`)
// Whole days left before the booked return time (the gateway refunds whole unused days only, if the contract allows).
const daysLeft = (b) => Math.floor((new Date(b.end) - Date.now()) / 86400000)

function note(b) {
  if (b.ext) return `تمديد ${dayWord(b.ext.days)} بانتظار المكتب`
  if (b.status === 'rejected') return 'رفضه المكتب، ورجع المبلغ'
  if (b.status === 'cancelled') return 'انلغى، ورجع المبلغ'
  if (b.status === 'active' && b.returnSubmitted) return 'سلّم المفتاح لموظف المكتب'
  if (b.status === 'active' && daysLeft(b) > 0) return `باقي ${dayWord(daysLeft(b))} على الإرجاع`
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

// The last list, kept while the renter moves between pages: coming back shows it at once and refreshes behind it.
let cached = null
let cachedFor = null // the token the list belongs to: another account never sees it
let lastSig = ''
let refreshing = false
// What the page shows depends on the status, the return, the report and a pending extension. The background refresh
// asks only for these and does the full load when they changed.
const sigOf = (rentals, reps, exts) => JSON.stringify([rentals.map((r) => [r.rental_id, r.status, r.end_at, r.odometer_km]), reps, exts])

function useApiBookings(toast) {
  const [s, setS] = useState(cached && cachedFor === getToken() ? { list: cached, loading: false, error: null } : { list: [], loading: true, error: null })
  const load = useCallback(async (quiet = false) => {
    if (quiet) {
      if (refreshing) return
      refreshing = true
      try {
        const { rentals } = await myRentals()
        const reps = await Promise.all(rentals.filter((r) => r.status === 'returned')
          .map((r) => getReport(r.rental_id).then((x) => `${r.rental_id}:${x.status}`).catch(() => '')))
        const exts = await Promise.all(rentals.filter((r) => ['contracted', 'active'].includes(r.status))
          .map((r) => listExtensions(r.rental_id).then((x) => `${r.rental_id}:${x.extensions.find((e) => e.status === 'pending')?.extension_id ?? ''}`).catch(() => '')))
        if (sigOf(rentals, reps, exts) === lastSig) return
      } catch {
        return
      } finally {
        refreshing = false
      }
    }
    try {
      const { rentals } = await myRentals()
      const reports = await Promise.all(rentals.map((r) => (['returned', 'closed'].includes(r.status) ? getReport(r.rental_id).catch(() => null) : null)))
      const exts = await Promise.all(rentals.map((r) => (['contracted', 'active'].includes(r.status)
        ? listExtensions(r.rental_id).then((x) => x.extensions.find((e) => e.status === 'pending') ?? null).catch(() => null) : null)))
      // the office's cover photo of each car
      const covers = Object.assign({}, ...await Promise.all([...new Set(rentals.map((r) => r.company_id))].map(officeCovers)))
      lastSig = sigOf(rentals, rentals.flatMap((r, i) => (r.status === 'returned' && reports[i] ? [`${r.rental_id}:${reports[i].status}`] : [])),
        rentals.flatMap((r, i) => (['contracted', 'active'].includes(r.status) ? [`${r.rental_id}:${exts[i]?.extension_id ?? ''}`] : [])))
      cachedFor = getToken()
      cached = rentals.map((r, i) => ({
        id: r.rental_id, status: r.status, start: r.start_at, end: r.end_at, total: r.total_sar,
        carName: `${r.car_make} ${r.car_model} ${r.car_year}`, officeName: r.company_name, photo: covers[r.car_id] ?? null,
        returnSubmitted: r.odometer_km != null, report: reports[i], amount: reports[i]?.renter_total_sar, ext: exts[i],
      }))
      setS({ loading: false, error: null, list: cached })
    } catch (error) {
      if (!quiet) setS((x) => ({ ...x, loading: false, error }))
    }
  }, [])
  useEffect(() => { load() }, [load])
  // The office accepting, the report arriving...: shown without reloading the page (every few seconds while the tab is visible).
  useEffect(() => {
    const tick = () => { if (!document.hidden) load(true) }
    const t = setInterval(tick, 3000)
    // The office's tab changed something: refresh now, even if this tab is in the background.
    const off = onPing(() => { load(true); setTimeout(() => load(true), 2500) })
    document.addEventListener('visibilitychange', tick)
    window.addEventListener('focus', tick)
    return () => { clearInterval(t); off(); document.removeEventListener('visibilitychange', tick); window.removeEventListener('focus', tick) }
  }, [load])
  const cancel = async (id) => {
    try {
      await cancelRental(id)
      toast('ألغيت الطلب، ويرجع لك المبلغ كامل')
    } catch (e) {
      toast(e?.code === 'invalid_transition' ? 'المكتب قبل الطلب. الإلغاء الحين يكون عن طريق المكتب.' : 'ما تم الإلغاء. حاول مرة ثانية.')
    }
    await load()
  }
  const extend = async (id, days) => {
    try {
      const e = await requestExtension(id, days)
      toast(`انرسل طلب التمديد (${num(e.amount_sar)} ريال)`)
    } catch (e) {
      toast(EXT_ERRORS[e?.code] ?? 'ما انرسل الطلب. حاول مرة ثانية.')
    }
    await load()
  }
  const withdraw = async (extId) => {
    try {
      await cancelExtension(extId)
      toast('سحبت طلب التمديد، ويرجع لك المبلغ')
    } catch {
      toast('المكتب رد على الطلب قبل السحب.')
    }
    await load()
  }
  return { ...s, cancel, extend, withdraw }
}

export default function MyBookings() {
  const { toast, session } = useDemo()
  // Hooks are called the same way every render: the source is fixed by the build (VITE_DEMO).
  const src = config.demo ? useDemoBookings() : useApiBookings(toast) // eslint-disable-line react-hooks/rules-of-hooks
  const [tab, setTab] = useState('now')
  const [asking, setAsking] = useState(null) // the booking whose cancel button was pressed once
  const [extending, setExtending] = useState(null) // { id, days }
  const list = src.list.filter((b) => (tab === 'past' ? isPast(b) : !isPast(b)))
  if (tab !== 'past') list.sort(byNow)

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
                    {src.extend && b.ext && <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => src.withdraw(b.ext.extension_id)}>سحب طلب التمديد</button>}
                    {src.extend && !b.ext && ['contracted', 'active'].includes(b.status) && !b.returnSubmitted && (extending?.id === b.id ? (
                      <span className="aj-extend">
                        <label className="aj-sr" htmlFor={`days-${b.id}`}>كم يوم؟</label>
                        <select id={`days-${b.id}`} className="aj-input" value={extending.days} onChange={(e) => setExtending({ ...extending, days: Number(e.target.value) })}>
                          {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{dayWord(n)}</option>)}
                        </select>
                        <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" onClick={() => { setExtending(null); src.extend(b.id, extending.days) }}>اطلب وادفع</button>
                        <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setExtending(null)}>تراجع</button>
                      </span>
                    ) : (
                      <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setExtending({ id: b.id, days: 1 })}>طلب تمديد</button>
                    ))}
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
