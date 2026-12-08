// Member 4 — predictive maintenance: which cars need an oil change soon, and which booking they would hit.
// An estimate of the next oil change from the odometer readings at returns and the last change, not the manufacturer's manual.
import { useState } from 'react'
import { Empty, Field, Icon, Modal, Pill } from '../../ui/index.js'
import { num } from '../../demo/logic.js'
import { clashText, inDays, intervalNote, ITEM, nearest, STATUS, useMaintenance } from './maintenance.js'
import { useOffice } from './useOffice.js'

function Record({ car, onSave, onClose }) {
  const [km, setKm] = useState(car.current_km ?? '')
  const ok = km !== '' && Number(km) >= 0
  return (
    <Modal title={`سجّلت تغيير الزيت · ${car.name}`} onClose={onClose}>
      <form className="aj-form" onSubmit={(e) => { e.preventDefault(); if (ok) Promise.resolve(onSave(car.car_id, 'oil', Number(km))).then(onClose, () => {}) }}>
        <Field label="قراءة العداد وقت تغيير الزيت (كم)" hint="من عداد السيارة اليوم أو من فاتورة الورشة">
          <input className="aj-input" type="number" min="0" inputMode="numeric" value={km} onChange={(e) => setKm(e.target.value)} autoFocus />
        </Field>
        <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ok}>حفظ</button>
      </form>
    </Modal>
  )
}

export default function Maintenance() {
  const { office, cars, bookings, setCarStatus } = useOffice()
  const { rows, loading, error, record } = useMaintenance(office.id, cars, bookings)
  const [rec, setRec] = useState(null)
  const list = rows ?? []
  const count = (s) => list.filter((r) => r.status === s).length
  const clashes = list.filter((r) => r.conflict)
  const stopped = (id) => cars.find((c) => c.id === id)?.status === 'maintenance'

  return (
    <>
      <div className="aj-ohead">
        <p className="aj-muted">الصيانة التنبؤية</p>
        <h1 className="aj-ohead-t">الصيانة</h1>
        <p className="aj-muted aj-small">{office.name} · {num(list.length)} مركبة</p>
      </div>
      <p className="aj-muted aj-small aj-mnote">توقّع موعد تغيير الزيت من قراءات العداد عند الإرجاع وآخر تغيير سجّلته. فترة كل سيارة من الشركة المصنعة أو موزّعها الإقليمي حيث وُجدت (مكتوب "من الشركة المصنعة")، وإلا فسقف تقديري ١٠٬٠٠٠ كم. الفرامل والإطارات تُفحص عند كل خدمة، ما لها كيلومترات ثابتة.</p>

      {error && <Empty title="ما قدرنا نحمّل الصيانة" text="حاول مرة ثانية بعد شوي." />}
      {loading && <p className="aj-muted">جاري التحميل…</p>}

      {rows && (
        <>
          <div className="aj-mstats">
            {['critical', 'soon', 'ok'].map((s) => (
              <div key={s} className="aj-card aj-mstat"><span className="aj-muted aj-small">{STATUS[s].label}</span><b className="num">{count(s)}</b></div>
            ))}
          </div>

          {clashes.map((car) => {
            const t = clashText(car)
            return (
              <section key={car.car_id} className="aj-card aj-mclash" aria-label={`تعارض صيانة ${car.name}`}>
                <div>
                  <p className="aj-mclash-h">{Icon.alert} {t.head}</p>
                  <p className="aj-muted aj-small">{t.how}</p>
                </div>
                <div className="aj-btns">
                  {stopped(car.car_id)
                    ? <Pill tone="info">موقوفة للصيانة</Pill>
                    : <button type="button" className="aj-btn aj-btn-sm aj-btn-ink" onClick={() => setCarStatus(car.car_id, 'maintenance')}>أوقفها للصيانة</button>}
                  <button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setRec(car)}>سجّلت تغيير الزيت</button>
                </div>
              </section>
            )
          })}

          <div className="aj-card aj-card-flush">
            <table className="aj-table aj-otable">
              <thead><tr><th>السيارة</th><th>العداد</th><th>تغيير الزيت</th><th>المتبقي</th><th>الحالة</th><th><span className="aj-sr">إجراء</span></th></tr></thead>
              <tbody>
                {list.map((car) => {
                  const n = nearest(car)
                  const st = STATUS[car.status]
                  const pct = n ? Math.min(100, Math.max(0, Math.round((n.km_since_service / n.interval_km) * 100))) : 0
                  return (
                    <tr key={car.car_id}>
                      <td data-l="السيارة"><b>{car.name}</b><br /><span className="aj-muted aj-small">{car.car_id}</span></td>
                      <td data-l="العداد" className="num">{car.current_km != null ? `${num(car.current_km)} كم` : '—'}<br />
                        <span className="aj-muted aj-small">{num(car.daily_km)} كم باليوم{car.daily_km_estimated ? ' (تقديري)' : ''}</span></td>
                      <td data-l="تغيير الزيت">
                        {n ? (
                          <>
                            <span className="aj-small aj-muted">{intervalNote(n)}</span>
                            <div className="aj-mbar" role="img" aria-label={`${pct}٪ من فترة ${ITEM[n.item]}`}><span style={{ width: `${pct}%`, background: st.bar }} /></div>
                          </>
                        ) : <span className="aj-muted">سجّل آخر تغيير للزيت</span>}
                      </td>
                      <td data-l="المتبقي" className="num">
                        {n ? (n.remaining_km <= 0 ? <b>تجاوزت الحد</b> : <>{num(n.remaining_km)} كم<br /><span className="aj-muted aj-small">{inDays(n.days_left)}</span></>) : '—'}
                      </td>
                      <td data-l="الحالة"><Pill tone={st.tone}>{st.label}</Pill></td>
                      <td className="aj-tact"><button type="button" className="aj-btn aj-btn-sm aj-btn-ghost" onClick={() => setRec(car)}>سجّلت تغيير الزيت</button></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      {rec && <Record car={rec} onSave={record} onClose={() => setRec(null)} />}
    </>
  )
}
