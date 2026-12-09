// Member 4 — office bookings: filter and search every booking, open one for its details, accept, reject or cancel it.
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { img } from '../../demo/data.js'
import { days, fDate, num, OFFICE_REPORT_STATUS as REPORT_STATUS, STATUS } from '../../demo/logic.js'
import { Empty, Field, Icon, Modal, Pill } from '../../ui/index.js'
import { dayWord } from './Dashboard.jsx'
import Deposit from './Deposit.jsx'
import Reputation from './Reputation.jsx'
import { receiveAndReview, useOffice } from './useOffice.js'

const TABS = [
  { id: 'all', label: 'الكل', has: () => true },
  { id: 'requested', label: 'بانتظار قبولك', has: (b) => b.status === 'requested' },
  { id: 'upcoming', label: 'مقبولة (قبل الاستلام)', has: (b) => b.status === 'contracted' },
  { id: 'active', label: 'مع العميل', has: (b) => b.status === 'active' },
  { id: 'returned', label: 'المراجعة', has: (b) => b.status === 'returned' },
  { id: 'done', label: 'مكتملة', has: (b) => b.status === 'closed' },
  { id: 'off', label: 'ملغاة', has: (b) => ['rejected', 'cancelled'].includes(b.status) },
]
// Why the office cancels an accepted booking before pickup (kept in the audit log; the renter is refunded in full).
const CANCEL_REASONS = ['السيارة تعطلت أو دخلت الصيانة', 'العميل ما حضر للاستلام', 'العميل طلب الإلغاء', 'العميل ما استوفى شروط الاستئجار']
// The booking's way, for the stepper. A returned booking is "قيد التأجير" until the report is closed.
const STEPS = [['requested', 'جديد'], ['contracted', 'مؤكد'], ['active', 'قيد التأجير'], ['closed', 'مكتمل']]
const stepOf = (s) => ({ requested: 0, contracted: 1, active: 2, returned: 2, closed: 3 }[s] ?? -1)
const statusOf = (b) => (b.report && b.status === 'returned' ? REPORT_STATUS[b.report.status] : STATUS[b.status])
const calendar = <span className="aj-tcal" aria-hidden="true">{Icon.calendar}</span>
const eye = (
  <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" />
  </svg>
)
const dots = <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="currentColor"><circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" /></svg>

// What the office can do with a booking, in the row menu and in the details panel.
function actionsOf(b, { accept, receive, go, ask }) {
  if (b.status === 'requested') return [{ label: 'قبول', tone: 'ok', run: () => accept(b.id) }, { label: 'رفض', tone: 'danger', run: () => ask({ kind: 'reject', b }) }]
  if (b.status === 'contracted') return [{ label: 'إلغاء الحجز', tone: 'danger', run: () => ask({ kind: 'cancel', b, reason: CANCEL_REASONS[0] }) }]
  if (b.status === 'active') return [{ label: 'استلمت السيارة', tone: 'ink', run: () => receiveAndReview(receive, b.id, go) }]
  if (b.report) return [{ label: b.report.status === 'awaiting_office_review' ? 'راجع التقرير' : 'عرض التقرير', tone: 'ink', to: `/office/review/${b.id}` }]
  return []
}

function RowMenu({ items, onDetails }) {
  // The menu floats over the page (fixed): inside the table's scroll box it would be cut off.
  const [open, setOpen] = useState(null) // { top, left } or null
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const close = (e) => { if (!ref.current?.contains(e.target)) setOpen(null) }
    const esc = (e) => e.key === 'Escape' && setOpen(null)
    const gone = () => setOpen(null)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    window.addEventListener('scroll', gone, true)
    window.addEventListener('resize', gone)
    return () => {
      document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc)
      window.removeEventListener('scroll', gone, true); window.removeEventListener('resize', gone)
    }
  }, [open])
  const toggle = (e) => {
    if (open) return setOpen(null)
    const r = e.currentTarget.getBoundingClientRect()
    const below = window.innerHeight - r.bottom > 200
    return setOpen({ left: Math.max(8, r.left), ...(below ? { top: r.bottom + 6 } : { bottom: window.innerHeight - r.top + 6 }) })
  }
  return (
    <span className="aj-rowmenu" ref={ref}>
      <button type="button" className="aj-sqbtn" aria-label="إجراءات" aria-haspopup="menu" aria-expanded={!!open} onClick={toggle}>{dots}</button>
      {open && (
        <span className="aj-obar-menu aj-rowmenu-pop" role="menu" style={open}>
          <button type="button" role="menuitem" onClick={() => { setOpen(null); onDetails() }}>{eye} التفاصيل</button>
          {items.map((a) => (a.to
            ? <Link key={a.label} to={a.to} role="menuitem">{Icon.doc} {a.label}</Link>
            : <button key={a.label} type="button" role="menuitem" className={a.tone === 'danger' ? 'bad' : ''} onClick={() => { setOpen(null); a.run() }}>{a.tone === 'danger' ? Icon.close : Icon.check} {a.label}</button>))}
        </span>
      )}
    </span>
  )
}

function Stepper({ b }) {
  if (['rejected', 'cancelled'].includes(b.status)) {
    return <p className="aj-stepper-off"><Pill tone="bad">{STATUS[b.status].label}</Pill> <span className="aj-muted aj-small">ورجع المبلغ للعميل</span></p>
  }
  const at = stepOf(b.status)
  return (
    <ol className="aj-stepper" aria-label="حالة الحجز">
      {STEPS.map(([k, label], i) => (
        <li key={k} className={i < at || (i === at && k === 'closed') ? 'done' : i === at ? 'now' : ''} aria-current={i === at ? 'step' : undefined}>
          <span className="aj-step-dot">{(i < at || (i === at && k === 'closed')) && Icon.check}</span>
          <span className="aj-small">{label}</span>
        </li>
      ))}
    </ol>
  )
}

function Details({ b, actions, busy, onClose }) {
  const rep = b.report
  const damages = rep ? rep.damages.filter((d) => d.state !== 'pre_existing' && d.state !== 'rejected').length : null
  const fees = rep ? rep.fees.reduce((s, f) => s + f.amount_sar, 0) : null
  const n = days(b.start, b.end)
  return (
    <section className="aj-card aj-ocard aj-bdet" id="booking-details" aria-label={`تفاصيل الحجز ${b.id}`}>
      <div className="aj-ocard-h">
        <h2 className="aj-h4">تفاصيل الحجز <span className="num">{b.id}</span></h2>{Icon.doc}
        <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost aj-ocard-cta" onClick={onClose}>{Icon.arrow} العودة</button>
      </div>

      <div className="aj-bdet-grid">
        <div className="aj-bdet-main">
          <div className="aj-bdet-sum">
            <div className="aj-bdet-car">
              {b.carObj.photo ? <img src={img(b.carObj.photo, 320)} alt="" /> : <span className="aj-bdet-noimg">{Icon.car}</span>}
              <div><b>{b.carObj.name}</b><span className="aj-muted aj-small">{[b.carObj.year, b.carObj.plate].filter(Boolean).join(' · ')}</span></div>
            </div>
            <div className="aj-bdet-cell">{calendar}<div><span className="num">{fDate(b.start)} – {fDate(b.end)}</span><span className="aj-muted aj-small">({dayWord(n)})</span></div></div>
            <div className="aj-bdet-cell"><span className="aj-tcal" aria-hidden="true">{Icon.user}</span><div><span>{b.renter}</span><Reputation companyId={b.carObj.office} renterId={b.renterId} /></div></div>
          </div>

          <div className="aj-bdet-costs">
            <h3 className="aj-h4">{Icon.shield} تفاصيل الفحص والتكاليف</h3>
            <div className="aj-tiles">
              <div className="aj-tile"><span>الإيجار المدفوع</span><b>{num(b.rent)} <small>ريال</small></b></div>
              <div className="aj-tile"><span>أضرار موثقة</span><b>{damages ?? '—'}</b></div>
              <div className="aj-tile"><span>رسوم إضافية</span><b>{fees != null ? <>{num(fees)} <small>ريال</small></> : '—'}</b></div>
              <div className="aj-tile"><span>على العميل بعد الإرجاع</span><b>{rep ? <>{num(rep.renter_total_sar)} <small>ريال</small></> : '—'}</b></div>
            </div>
            {!rep && <p className="aj-muted aj-small">الأضرار والرسوم تطلع بعد ما تستلم السيارة ويجهز تقرير الفحص.</p>}
            {b.status === 'requested' && <Deposit companyId={b.carObj.office} booking={b} />}
          </div>
        </div>

        <aside className="aj-bdet-side">
          <h3 className="aj-h4">حالة الحجز</h3>
          <Stepper b={b} />
          {b.tajeer && <p className="aj-muted aj-small">رقم عقد التأجير: <span className="num">{b.tajeer}</span></p>}
          <div className="aj-bdet-act">
            {actions.map((a) => (a.to
              ? <Link key={a.label} to={a.to} className="aj-btn aj-btn-ink">{Icon.doc} {a.label}</Link>
              : <button key={a.label} type="button" className={`aj-btn aj-btn-${a.tone === 'danger' ? 'ghost aj-btn-bad' : a.tone}`} disabled={!!busy} onClick={a.run}>{a.label}</button>))}
            {actions.length === 0 && <p className="aj-muted aj-small">ما فيه إجراء على هالحجز.</p>}
          </div>
        </aside>
      </div>
    </section>
  )
}

export default function Bookings() {
  const { office, bookings, accept, reject, receive, busy, officeCancel } = useOffice()
  const [tab, setTab] = useState('all')
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(null)
  const [confirm, setConfirm] = useState(null) // { kind: 'reject' | 'cancel', b, reason }
  const go = useNavigate()
  const ask = (c) => setConfirm(c)
  const words = q.trim().toLowerCase()
  const found = (b) => !words || [b.id, b.renter, b.carObj.name].some((t) => String(t ?? '').toLowerCase().includes(words))
  const list = bookings.filter((b) => TABS.find((t) => t.id === tab).has(b) && found(b))
    .sort((a, b) => new Date(b.start) - new Date(a.start))
  const count = (id) => bookings.filter(TABS.find((t) => t.id === id).has).length
  const selected = bookings.find((b) => b.id === open)
  const show = (id) => {
    setOpen(id)
    requestAnimationFrame(() => document.getElementById('booking-details')?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }
  const ctx = { accept, receive, go, ask }

  const done = async () => {
    const { kind, b, reason } = confirm
    try {
      if (kind === 'reject') await reject(b.id)
      else await officeCancel(b.id, reason)
      setConfirm(null)
    } catch {
      // the toast says what went wrong; the window stays open
    }
  }

  return (
    <>
      <div className="aj-ohead">
        <p className="aj-muted">إدارة الحجوزات</p>
        <h1 className="aj-ohead-t">الحجوزات</h1>
        <p className="aj-muted aj-small">{office.name} · {num(bookings.length)} حجز</p>
      </div>

      <section className="aj-card aj-ocard">
        <div className="aj-ocard-h"><h2 className="aj-h4">الحجوزات الحالية</h2>{Icon.calendar}</div>
        <div className="aj-btools">
          <div className="aj-bchips" role="tablist" aria-label="تصفية الحجوزات">
            {TABS.map((t) => (
              <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? 'on' : ''} onClick={() => setTab(t.id)}>
                {t.label} ({count(t.id)})
              </button>
            ))}
          </div>
          <label className="aj-bsearch">
            <span className="aj-sr">بحث</span>
            <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="ابحث برقم الحجز أو اسم العميل أو السيارة…" />
            {Icon.search}
          </label>
        </div>

        {list.length ? (
          <div className="aj-table-wrap">
            <table className="aj-table aj-otable aj-dtable aj-btable">
              <thead><tr><th>رقم الحجز</th><th>العميل</th><th>السيارة</th><th>فترة التأجير</th><th>الحالة</th><th><span className="aj-sr">الإجراءات</span></th></tr></thead>
              <tbody>
                {list.map((b) => {
                  const st = statusOf(b)
                  return (
                    <tr key={b.id} className={open === b.id ? 'on' : ''}>
                      <td data-l="رقم الحجز" className="num aj-nw"><b>{b.id}</b></td>
                      <td data-l="العميل"><span className="aj-tuser">{Icon.user}<span>{b.renter}<Reputation companyId={office.id} renterId={b.renterId} /></span></span></td>
                      <td data-l="السيارة"><span className="aj-tcar">{b.carObj.photo && <img src={img(b.carObj.photo, 160)} alt="" loading="lazy" />}{b.carObj.name}</span></td>
                      <td data-l="فترة التأجير" className="num"><span className="aj-tdates">{calendar}<span><span className="aj-nw">{fDate(b.start)} – {fDate(b.end)}</span><br /><span className="aj-muted aj-small">({dayWord(days(b.start, b.end))})</span></span></span></td>
                      <td data-l="الحالة"><Pill tone={st.tone}>{st.label}</Pill></td>
                      <td className="aj-tact">
                        <span className="aj-bacts">
                          <button type="button" className="aj-sqbtn" aria-label={`تفاصيل ${b.id}`} onClick={() => show(b.id)}>{eye}</button>
                          <RowMenu items={actionsOf(b, ctx)} onDetails={() => show(b.id)} />
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : <Empty title={words ? 'ما لقينا حجز بهالبحث' : 'ما فيه حجوزات هنا'} />}
      </section>

      {selected && <Details b={selected} actions={actionsOf(selected, ctx)} busy={busy} onClose={() => setOpen(null)} />}

      {confirm && (
        <Modal title={confirm.kind === 'reject' ? `رفض الطلب ${confirm.b.id}` : `إلغاء الحجز ${confirm.b.id}`} onClose={() => setConfirm(null)}>
          <div className="aj-form">
            <p className="aj-small">
              {confirm.kind === 'reject'
                ? `بنرفض طلب ${confirm.b.renter}، ويرجع له ${num(confirm.b.rent)} ريال كامل.`
                : `بنلغي حجز ${confirm.b.renter} قبل الاستلام، ويرجع له ${num(confirm.b.rent)} ريال كامل، وينقفل عقد التأجير.`}
            </p>
            {confirm.kind === 'cancel' && (
              <Field label="سبب الإلغاء">
                <select className="aj-input" value={confirm.reason} onChange={(e) => setConfirm({ ...confirm, reason: e.target.value })}>
                  {CANCEL_REASONS.map((r) => <option key={r}>{r}</option>)}
                </select>
              </Field>
            )}
            <div className="aj-btns">
              <button type="button" className="aj-btn aj-btn-danger" disabled={!!busy} onClick={done}>
                {busy ? 'جاري…' : confirm.kind === 'reject' ? 'تأكيد الرفض والاسترداد' : 'تأكيد الإلغاء والاسترداد'}
              </button>
              <button type="button" className="aj-btn aj-btn-ghost" onClick={() => setConfirm(null)}>تراجع</button>
            </div>
          </div>
        </Modal>
      )}
    </>
  )
}
