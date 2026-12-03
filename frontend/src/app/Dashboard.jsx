// Branch dashboard — Member 4.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, ScanLine } from 'lucide-react'
import { compare } from '../api/vision.js'
import { Badge, Button, Card, CarBlueprint, Eyebrow, PageHeader, Stat, partLabel, SEVERITY_LABELS, TYPE_LABELS } from '../ui/index.js'
import { BRANCH, INSURANCE, KPIS, RENTALS, STATUS } from './demoData.js'
import './dashboard.css'

const RETURNING = RENTALS[0]

export default function Dashboard() {
  const [damages, setDamages] = useState([])
  const [selected, setSelected] = useState(null)
  const [showOld, setShowOld] = useState(true)

  useEffect(() => {
    compare(RETURNING.rental_id, {}, {}).then((res) => {
      setDamages(res.damages)
      setSelected(res.damages.find((d) => d.is_new) ?? res.damages[0] ?? null)
    })
  }, [])

  const newCount = damages.filter((d) => d.is_new).length

  return (
    <>
      <PageHeader
        index="01"
        eyebrow={BRANCH.name}
        title="لوحة الفرع"
        subtitle="كل ما يحتاج تدخلك اليوم في مكان واحد."
        actions={
          <>
            <Button variant="ghost" as={Link} to="/bookings">حجز جديد</Button>
            <Button variant="primary" as={Link} to={`/pickup/${RETURNING.rental_id}`}>
              <ScanLine size={16} aria-hidden="true" /> بدء استلام
            </Button>
          </>
        }
      />

      <div className="kpis">
        {KPIS.map((k, i) => (
          <div key={k.label} className="rise" style={{ animationDelay: `${i * 60}ms` }}>
            <Stat {...k} />
          </div>
        ))}
      </div>

      <Card night className="returning rise" style={{ animationDelay: '200ms' }}>
        <div className="returning-head">
          <div>
            <Eyebrow index="02">إرجاع الآن</Eyebrow>
            <h2>{RETURNING.car} · <span className="num">{RETURNING.plate}</span></h2>
            <p>
              {RETURNING.renter} · تأمين {INSURANCE[RETURNING.insurance_type]} · عقد تأجير <span className="num">{RETURNING.tajeer}</span>
            </p>
          </div>
          <div className="returning-actions">
            <label className="toggle">
              <input type="checkbox" checked={showOld} onChange={(e) => setShowOld(e.target.checked)} />
              إظهار الأضرار السابقة
            </label>
          </div>
        </div>

        <div className="returning-body">
          <CarBlueprint damages={damages} selectedId={selected?.damage_id} onSelect={setSelected} showOld={showOld} />

          <aside className="damage-panel" aria-live="polite">
            <span className="damage-count">
              <span className="num">{newCount}</span> {newCount === 1 ? 'ضرر جديد' : 'أضرار جديدة'}
            </span>
            {selected ? (
              <>
                <Badge tone={selected.is_new ? 'accent' : 'neutral'} dot>{selected.is_new ? 'جديد' : 'مسجل وقت الاستلام'}</Badge>
                <h3>{partLabel(selected)}</h3>
                <dl>
                  <div><dt>النوع</dt><dd>{TYPE_LABELS[selected.type]}</dd></div>
                  <div><dt>الشدة</dt><dd>{SEVERITY_LABELS[selected.severity]}</dd></div>
                  <div><dt>ثقة النموذج</dt><dd className="num">{Math.round(selected.confidence * 100)}%</dd></div>
                </dl>
                <div className="photo-pair">
                  <figure><div className="photo-ph">قبل</div><figcaption>الاستلام</figcaption></figure>
                  <figure><div className={['photo-ph', selected.is_new && 'is-new'].filter(Boolean).join(' ')}>بعد</div><figcaption>الإرجاع</figcaption></figure>
                </div>
              </>
            ) : (
              <p className="muted">اختر ضررًا من المخطط.</p>
            )}
            <div className="damage-actions">
              <Button variant="night" size="sm" as={Link} to={`/return/${RETURNING.rental_id}`}>المقارنة الكاملة</Button>
              <Button variant="accent" size="sm" as={Link} to={`/settlement/${RETURNING.rental_id}`}>
                إنشاء المخالصة <ArrowLeft size={14} aria-hidden="true" />
              </Button>
            </div>
          </aside>
        </div>
      </Card>

      <section className="rentals rise" style={{ animationDelay: '280ms' }}>
        <div className="rentals-head">
          <Eyebrow index="03">العقود النشطة</Eyebrow>
          <span className="muted num" style={{ fontSize: 13 }}>{RENTALS.length}</span>
        </div>
        <Card style={{ padding: 0 }}>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>العقد</th>
                  <th>رقم تأجير</th>
                  <th>السيارة</th>
                  <th>المستأجر</th>
                  <th>التأمين</th>
                  <th>موعد الإرجاع</th>
                  <th>الحالة</th>
                </tr>
              </thead>
              <tbody>
                {RENTALS.map((r) => (
                  <tr key={r.rental_id}>
                    <td><Link to={`/return/${r.rental_id}`} className="num" style={{ fontWeight: 600 }}>{r.rental_id}</Link></td>
                    <td className="num muted">{r.tajeer}</td>
                    <td>{r.car}<div className="muted" style={{ fontSize: 12 }}>{r.plate}</div></td>
                    <td>{r.renter}</td>
                    <td>{INSURANCE[r.insurance_type]}</td>
                    <td>{r.due}</td>
                    <td><Badge tone={STATUS[r.status].tone} dot>{STATUS[r.status].label}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </section>
    </>
  )
}
