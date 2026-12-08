// Member 4 — office fleet: cars, status and daily price; add a car.
import { useRef, useState } from 'react'
import { CATEGORIES, img, PHOTOS } from '../../demo/data.js'
import { CAR_STATUS, num } from '../../demo/logic.js'
import { Field, Icon, Modal, Pill } from '../../ui/index.js'
import { config } from '../../api/config.js'
import { Kpi, RING } from './Dashboard.jsx'
import { useOffice } from './useOffice.js'

const NEW = { name: '', year: 2024, cat: 'suv', seats: 5, price: 250, plate: '', photo: PHOTOS.lcWhite }

function AddCar({ office, onAdd, onClose }) {
  const [c, setC] = useState(NEW)
  const set = (k) => (e) => setC({ ...c, [k]: e.target.type === 'number' || k === 'year' || k === 'seats' ? Number(e.target.value) : e.target.value })
  const ok = c.name.trim() && c.plate.trim() && c.price > 0
  return (
    <Modal title="أضف سيارة" onClose={onClose} wide>
      <form className="aj-form" onSubmit={(e) => { e.preventDefault(); if (ok) { Promise.resolve(onAdd({ ...c, office, status: 'available' })).then(onClose, () => {}) } }}>
        <Field label="الموديل"><input className="aj-input" value={c.name} onChange={set('name')} placeholder="مثلاً: تويوتا لاندكروزر" autoFocus /></Field>
        <div className="aj-row2">
          <Field label="سنة الصنع"><select className="aj-input" value={c.year} onChange={set('year')}>{[2025, 2024, 2023, 2022, 2021, 2020].map((y) => <option key={y}>{y}</option>)}</select></Field>
          <Field label="الفئة"><select className="aj-input" value={c.cat} onChange={set('cat')}>{CATEGORIES.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}</select></Field>
        </div>
        <div className="aj-row2">
          <Field label="اللوحة"><input className="aj-input" value={c.plate} onChange={set('plate')} placeholder="ر ي د 1234" /></Field>
          <Field label="السعر اليومي (ريال)"><input className="aj-input" type="number" min="1" inputMode="numeric" value={c.price} onChange={set('price')} /></Field>
        </div>
        {config.demo && (
        <Field label="الصورة">
          <div className="aj-pickphoto">
            {Object.values(PHOTOS).map((p) => (
              <button key={p} type="button" aria-pressed={c.photo === p} className={c.photo === p ? 'on' : ''} onClick={() => setC({ ...c, photo: p })}><img src={img(p, 200)} alt="" /></button>
            ))}
          </div>
        </Field>
        )}
        <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ok}>أضف للأسطول</button>
      </form>
    </Modal>
  )
}

// API mode: the office's own photos of the car (stored on the gateway, shown to renters; the first is the cover).
function CarPhotos({ car, onAdd, onRemove, busy }) {
  const input = useRef(null)
  const photos = car.photos ?? []
  return (
    <div className="aj-cphotos">
      <div className="aj-cphotos-row">
        {photos.map((u, i) => (
          <span key={u} className="aj-cphoto">
            <img src={img(u, 160)} alt={i === 0 ? 'صورة الغلاف' : ''} loading="lazy" />
            <button type="button" aria-label="احذف الصورة" onClick={() => onRemove(car.id, u)}>×</button>
          </span>
        ))}
        {photos.length < 6 && (
          <button type="button" className="aj-cphoto-add" disabled={busy} onClick={() => input.current?.click()}>{Icon.camera} أضف صورة</button>
        )}
      </div>
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => {
        const f = e.target.files?.[0]
        e.target.value = ''
        if (f) onAdd(car.id, f).catch(() => {})
      }} />
    </div>
  )
}

export default function Fleet() {
  const { office, cars, addCar, setCarStatus, setPrice, addCarPhoto, removeCarPhoto, busy } = useOffice()
  const [adding, setAdding] = useState(false)
  const [filter, setFilter] = useState('all')
  const list = cars.filter((c) => filter === 'all' || c.status === filter)

  const n = (k) => cars.filter((c) => c.status === k).length
  const share = (k) => (cars.length ? `${Math.round((n(k) / cars.length) * 100)}% من الأسطول` : '—')
  const sq = (k) => <span className="aj-sq" style={{ background: RING[k] }} />

  return (
    <>
      <div className="aj-rhead aj-rhead-add">
        <div className="aj-ohead">
          <p className="aj-muted">إدارة المركبات</p>
          <h1 className="aj-ohead-t">الأسطول</h1>
          <p className="aj-muted aj-small">{office.name} · {num(cars.length)} مركبة</p>
        </div>
        <button type="button" className="aj-btn aj-btn-ink" onClick={() => setAdding(true)}>{Icon.plus} أضف سيارة</button>
      </div>

      <div className="aj-kpis aj-okpis">
        {Object.entries(CAR_STATUS).map(([k, v]) => <Kpi key={k} icon={sq(k)} label={v.label} value={n(k)} foot={share(k)} />)}
      </div>

      <section className="aj-card aj-ocard">
        <div className="aj-ocard-h"><h2 className="aj-h4">المركبات</h2>{Icon.car}</div>
        <div className="aj-tabs aj-otabs-in" role="tablist">
          <button type="button" role="tab" aria-selected={filter === 'all'} className={filter === 'all' ? 'on' : ''} onClick={() => setFilter('all')}>الكل ({cars.length})</button>
          {Object.entries(CAR_STATUS).map(([k, v]) => (
            <button key={k} type="button" role="tab" aria-selected={filter === k} className={filter === k ? 'on' : ''} onClick={() => setFilter(k)}>{v.label} ({n(k)})</button>
          ))}
        </div>

      <div className="aj-fleet">
        {list.map((c) => {
          const locked = c.status === 'rented' || c.status === 'awaiting_review'
          return (
            <article key={c.id} className="aj-fcar">
              <div className="aj-fcar-img"><img src={img(c.photo, 600)} alt="" loading="lazy" /><Pill tone={CAR_STATUS[c.status].tone}>{CAR_STATUS[c.status].label}</Pill></div>
              <div className="aj-fcar-b">
                <div className="aj-fcar-t">
                  <h3 className="aj-h4">{c.name}</h3>
                  <span className="aj-muted aj-small">{c.year}</span>
                </div>
                <p className="aj-fcar-spec aj-small">
                  <span>{Icon.doc}{c.plate}</span>
                  {c.km != null && <span>{Icon.gauge}{num(c.km)} كم</span>}
                  <span>{Icon.seat}{c.seats} مقاعد</span>
                </p>
                <div className="aj-row2">
                  <Field label="السعر اليومي">
                    {setPrice
                      ? <input className="aj-input" type="number" min="1" inputMode="numeric" defaultValue={c.price} onBlur={(e) => Number(e.target.value) > 0 && setPrice(c.id, Number(e.target.value))} />
                      : <p className="aj-fcar-price num">{num(c.price)} ريال</p>}
                  </Field>
                  <Field label="الحالة">
                    <select className="aj-input" value={c.status} disabled={locked} onChange={(e) => setCarStatus(c.id, e.target.value)}>
                      {locked ? <option value={c.status}>{CAR_STATUS[c.status].label}</option> : ['available', 'maintenance'].map((k) => <option key={k} value={k}>{CAR_STATUS[k].label}</option>)}
                    </select>
                  </Field>
                </div>
                {addCarPhoto && <CarPhotos car={c} onAdd={addCarPhoto} onRemove={removeCarPhoto} busy={busy === 'photo'} />}
              </div>
            </article>
          )
        })}
      </div>
      {!list.length && <p className="aj-muted aj-none">ما فيه سيارات بهالحالة</p>}
      </section>
      {adding && <AddCar office={office.id} onAdd={addCar} onClose={() => setAdding(false)} />}
    </>
  )
}
