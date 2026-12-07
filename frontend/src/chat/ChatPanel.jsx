// Member 4 — Ask AJEER conversation: text or voice, offers with a booking draft, clauses, scratch photo.
// Used by the floating dock on every page and by the full pages /ask and /chat/:rentalId.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { img } from '../demo/data.js'
import { fRange, num } from '../demo/logic.js'
import { toIso, ymd } from '../demo/dates.js'
import { useDemo } from '../demo/store.jsx'
import { Icon } from '../ui/index.js'
import { photoAnswer, think } from './brain.js'
import { useVoice } from './useVoice.js'
import { config } from '../api/config.js'
import { chat, uploadPhoto } from '../api/gateway.js'
import { getDeviceId } from '../inspection/device.js'
import { CAPTURE_ORDER, VIEW_LABEL } from '../inspection/labels.js'

// The location stored with a scratch photo (PhotoRecord.lat/lng), asked once when the renter sends one.
const here = () => new Promise((ok, fail) => {
  if (!('geolocation' in navigator)) return fail(new Error('no_geo'))
  navigator.geolocation.getCurrentPosition((p) => ok({ lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6) }),
    fail, { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 })
})

// The office whose policy answers: the car's office, or the office of the rental's car. None in the marketplace.
function officeFor(ctx, state) {
  const carOffice = (id) => state.cars.find((c) => c.id === id)?.office ?? null
  if (ctx.mode === 'car') return carOffice(ctx.carId)
  if (ctx.mode === 'rental') return carOffice(state.bookings.find((b) => b.id === ctx.rentalId)?.car)
  return null
}
import './chat.css'

// Gateway ChatResponse -> the bubble's shape. Offers and the draft come from the tools (search_cars, prepare_booking):
// the agent never books. Dates go to the pages as YYYY-MM-DD (local day), like the search page.
export function liveAnswer(r) {
  const draft = r.booking_draft
  const f = r.search // the filters search_cars ran with: dates, category, budget
  const span = draft ?? f
  const from = span ? ymd(new Date(span.start_at)) : null
  const to = span ? ymd(new Date(span.end_at)) : null
  const q = from ? `?from=${from}&to=${to}` : ''
  const offers = (r.offers ?? []).map((o) => ({
    car: { id: o.car.car_id, name: `${o.car.make} ${o.car.model}`, year: o.car.year, price: o.car.daily_rate_sar, photo: null },
    office: { name: o.company_name },
    details: `/cars/${o.car.car_id}${q}`,
  }))
  const cats = new Set((r.offers ?? []).map((o) => o.car.category))
  const search = new URLSearchParams(from ? { from, to } : {})
  const cat = f?.category ?? (cats.size === 1 ? [...cats][0] : null)
  if (cat) search.set('cat', cat)
  if (f?.max_daily_rate_sar) search.set('budget', String(Math.round(f.max_daily_rate_sar)))
  return {
    text: r.answer,
    clauses: r.clauses,
    needsStaff: r.needs_staff,
    offers,
    // Checkout still runs on the demo store, so the draft opens the car's page (dates filled), where the renter books.
    draft: draft && {
      car: { name: offers.find((o) => o.car.id === draft.car_id)?.car.name ?? draft.car_id },
      office: { name: draft.company_name },
      from, to, total: draft.total_sar,
      link: `/cars/${draft.car_id}${q}`,
    },
    link: offers.length > 0 ? { to: `/search?${search}`, label: 'شوف كل النتائج' } : null,
  }
}

const CHIPS = {
  market: ['أبي عائلية بحدود 300 باليوم', 'جيب من بكرة 3 أيام', 'وش الفرق بين الشامل وضد الغير؟'],
  car: ['كم أدفع لو صار خدش؟', 'كم الكيلومترات المسموحة؟', 'متى يتأكد حجزي؟'],
  rental: ['أبي أمدد يومين', 'لو تأخرت كم علي؟', 'كم الوقود؟'],
  office: ['كم سيارة تطلع اليوم؟', 'وش الطلبات الجديدة؟', 'كم دخل الشهر؟'],
}
const HELLO = {
  market: 'قل لي ميزانيتك وتواريخك، وأدوّر لك في كل المكاتب.',
  car: 'اسألني عن شروط هالسيارة قبل لا تحجز.',
  rental: 'اسألني عن عقدك، أو أرسل صورة خدش وأقول لك وش يقول العقد.',
  office: 'اسألني عن يومك: السيارات اللي تطلع وترجع، الطلبات، التقارير، الأسطول والدخل.',
}

// "[مثال] مكتب الريم — Policy §4.2 (p. 2)" -> "مكتب الريم · البند 4.2": Latin refs inside Arabic text break the line order.
export function clauseLabel(ref) {
  const m = ref.match(/^(?:(.*?)\s+—\s+)?Policy\s*§\s*([\d.]+)/)
  if (m) return [m[1]?.replace(/^\[مثال\]\s*/, ''), `البند ${m[2]}`].filter(Boolean).join(' · ')
  const reg = ref.match(/^(لائحة [^§]*?)\s*§\s*(\d+)/) // TGA regulation: cite the article
  if (reg) return `${reg[1]} · المادة ${reg[2]}`
  return ref.replace(/\s*\(p\.\s*(\d+)\)/, ' (ص $1)')
}

function Offer({ o, onGo }) {
  return (
    <div className="aj-coffer">
      <img src={img(o.car.photo, 240)} alt="" loading="lazy" />
      <div>
        <b>{o.car.name} {o.car.year}</b>
        <span className="aj-muted aj-small">{o.office.name} · {num(o.car.price)} ريال/يوم</span>
      </div>
      <Link to={o.details} className="aj-btn aj-btn-sm aj-btn-ghost" onClick={onGo}>التفاصيل</Link>
    </div>
  )
}

// "البند 4.2" / "المادة 35" in the answer -> the clause it cites (same numbering as clauseLabel).
const CITE = /(البند|المادة)\s*([\d.]+\d|\d)/g
function citeIndex(clauses, kind, n) {
  return clauses.findIndex((c) => {
    const label = clauseLabel(c.ref)
    return kind === 'البند' ? label.includes(`البند ${n}`) : label.includes(`المادة ${n}`)
  })
}

// NotebookLM-style: every cited clause is a numbered marker in the text; pressing it shows the clause's own words.
function CitedText({ text, clauses, open, onOpen }) {
  if (!clauses?.length) return <p>{text}</p>
  const parts = []
  let last = 0
  for (const m of text.matchAll(CITE)) {
    const i = citeIndex(clauses, m[1], m[2])
    if (i < 0) continue
    parts.push(text.slice(last, m.index))
    parts.push(
      <button key={m.index} type="button" className={`aj-cite ${open === i ? 'on' : ''}`} aria-expanded={open === i}
        aria-label={`المصدر ${i + 1}: ${clauseLabel(clauses[i].ref)}`} onClick={() => onOpen(open === i ? null : i)}>
        {m[0]}<sup>{i + 1}</sup>
      </button>,
    )
    last = m.index + m[0].length
  }
  parts.push(text.slice(last))
  return <p>{parts}</p>
}

function Sources({ clauses, open, onOpen }) {
  const c = open != null ? clauses[open] : null
  return (
    <div className="aj-cl">
      <div className="aj-cl-list" role="group" aria-label="المصادر">
        {clauses.map((x, i) => (
          <button key={x.ref} type="button" className={`aj-cite ${open === i ? 'on' : ''}`} aria-expanded={open === i}
            onClick={() => onOpen(open === i ? null : i)}>
            <sup>{i + 1}</sup> {clauseLabel(x.ref)}
          </button>
        ))}
      </div>
      {c && (
        <blockquote className="aj-cl-quote">
          <b>{clauseLabel(c.ref)}</b>
          <span>{c.text}</span>
        </blockquote>
      )}
    </div>
  )
}

function Bubble({ m, onGo }) {
  const [open, setOpen] = useState(null) // the clause being read
  const clauses = m.clauses ?? []
  return (
    <div className={`aj-msg ${m.me ? 'me' : ''}`}>
      {m.photo && <img src={m.photo} alt="" className="aj-msg-photo" />}
      {m.text && <CitedText text={m.text} clauses={clauses} open={open} onOpen={setOpen} />}
      {m.list && <ul className="aj-msg-list">{m.list.map((x) => <li key={x}>{x}</li>)}</ul>}
      {m.offers?.length > 0 && <div className="aj-coffers">{m.offers.map((o) => <Offer key={o.car.id} o={o} onGo={onGo} />)}</div>}
      {m.draft && (
        <div className="aj-draft">
          <span className="aj-muted aj-small">مسودة حجز · ما ينحجز إلا إذا أكدت</span>
          <b>{m.draft.car.name} · {m.draft.office.name}</b>
          <span className="aj-small">{fRange(toIso(m.draft.from), toIso(m.draft.to))} · {num(m.draft.total)} ريال</span>
          <Link to={m.draft.link} className="aj-btn aj-btn-sm aj-btn-ink" onClick={onGo}>أكّد واحجز</Link>
        </div>
      )}
      {clauses.length > 0 && <Sources clauses={clauses} open={open} onOpen={setOpen} />}
      {m.link && <Link to={m.link.to} className="aj-btn aj-btn-sm aj-btn-ghost aj-msg-link" onClick={onGo}>{m.link.label}</Link>}
      {m.needsStaff && <span className="aj-clause">محوّل لموظف المكتب</span>}
    </div>
  )
}

export default function ChatPanel({ ctx, full, onNavigate }) {
  const state = useDemo()
  const [msgs, setMsgs] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [voiceOn, setVoiceOn] = useState(false)
  const voice = useVoice()
  const end = useRef(null)
  const file = useRef(null)
  const timer = useRef()
  const mode = ctx.mode

  useEffect(() => () => clearTimeout(timer.current), [])
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [msgs, busy])

  const reply = (a) => {
    setBusy(true)
    timer.current = setTimeout(() => {
      setBusy(false)
      setMsgs((l) => [...l, a])
      if (voiceOn && a.text) voice.speak([a.text, ...(a.list ?? [])].join('. '))
    }, 700)
  }
  const ask = (q) => {
    q = q.trim()
    if (!q || busy) return
    setMsgs((l) => [...l, { me: true, text: q }])
    setText('')
    // The office assistant needs the office's login (the gateway reads its company from the token): API mode only.
    if (config.liveAgent && (mode !== 'office' || !config.demo)) return askLive(q)
    reply(think(q, ctx, state))
  }
  // Live agent (VITE_AGENT_LIVE=true): POST /chat on the gateway (GPT + policy service). The office assistant stays local.
  const askLive = async (q) => {
    setBusy(true)
    const companyId = officeFor(ctx, state)
    let a
    try {
      const r = await chat({ companyId, rentalId: ctx.mode === 'rental' ? ctx.rentalId : null, message: q })
      a = liveAnswer(r)
    } catch {
      a = config.demo
        ? { ...think(q, ctx, state), list: undefined, text: 'الخادم ما يرد الحين، هذا جواب العرض التجريبي: ' + think(q, ctx, state).text }
        : { text: 'الخادم ما يرد الحين. حاول بعد شوي.' }
    }
    setBusy(false)
    setMsgs((l) => [...l, a])
    if (voiceOn && a.text) voice.speak(a.text)
  }
  const [pending, setPending] = useState(null) // a scratch photo waiting for the renter to say where it is (API mode)
  const sendPhoto = (f) => {
    if (!f) return
    const url = URL.createObjectURL(f)
    if (config.liveAgent && !config.demo && mode === 'rental') {
      setPending({ file: f, url })
      return
    }
    setMsgs((l) => [...l, { me: true, text: 'صورة خدش', photo: url }])
    reply(photoAnswer(ctx, state))
  }
  // API mode: the photo is locked in the gateway (stage incident, hash, time, place), then the agent inspects it.
  const sendPending = async (view) => {
    const { file, url } = pending
    setPending(null)
    setMsgs((l) => [...l, { me: true, text: `صورة خدش · ${VIEW_LABEL[view]}`, photo: url }])
    setBusy(true)
    let a
    try {
      const geo = await here().catch(() => null)
      if (!geo) {
        a = { text: 'نحتاج موقعك عشان نوثّق الصورة. اسمح بالموقع للمتصفح وأرسلها مرة ثانية.' }
      } else {
        const photo = await uploadPhoto(ctx.rentalId, { stage: 'incident', view, takenAt: new Date().toISOString(), ...geo, deviceId: getDeviceId(), file })
        a = liveAnswer(await chat({ rentalId: ctx.rentalId, message: 'وش يقول عقدي عن هالضرر؟', photoUrl: photo.url }))
      }
    } catch (e) {
      a = { text: e?.code === 'wrong_stage' ? 'الصور ترسلها خلال الإيجار، بعد ما تستلم السيارة.' : 'ما وصلت الصورة. حاول مرة ثانية.' }
    }
    setBusy(false)
    setMsgs((l) => [...l, a])
  }
  const mic = () => {
    if (voice.listening) return voice.stop()
    voice.listen((t, final) => { setText(t); if (final) ask(t) })
  }

  const asked = new Set(msgs.filter((m) => m.me).map((m) => m.text))
  const chips = CHIPS[mode].filter((c) => !asked.has(c))

  return (
    <div className={`aj-panel ${full ? 'full' : ''}`}>
      <div className="aj-panel-body" aria-live="polite">
        <div className="aj-msg"><p>{HELLO[mode]}</p></div>
        {msgs.map((m, n) => <Bubble key={n} m={m} onGo={onNavigate} />)}
        {pending && (
          <div className="aj-msg">
            <img src={pending.url} alt="" className="aj-msg-photo" />
            <p>وين مكان الخدش في السيارة؟</p>
            <div className="aj-views" role="group" aria-label="مكان الخدش">
              {CAPTURE_ORDER.map((v) => <button key={v} type="button" onClick={() => sendPending(v)}>{VIEW_LABEL[v]}</button>)}
              <button type="button" className="aj-views-x" onClick={() => setPending(null)}>إلغاء</button>
            </div>
          </div>
        )}
        {busy && <div className="aj-msg"><span className="aj-dots" aria-label="يكتب"><i /><i /><i /></span></div>}
        <div ref={end} />
      </div>

      {chips.length > 0 && (
        <div className="aj-sugg">
          {chips.map((c) => <button key={c} type="button" onClick={() => ask(c)}>{c}</button>)}
          {mode === 'rental' && <button type="button" onClick={() => file.current?.click()}>{Icon.camera} أرسل صورة خدش</button>}
        </div>
      )}

      <form className="aj-composer" onSubmit={(e) => { e.preventDefault(); ask(text) }}>
        {voice.canSpeak && (
          <button type="button" className={`aj-cbtn ${voiceOn ? 'on' : ''}`} aria-pressed={voiceOn} aria-label="قراءة الرد بالصوت" title="قراءة الرد بالصوت" onClick={() => setVoiceOn(!voiceOn)}>{Icon.speaker}</button>
        )}
        {mode === 'rental' && <button type="button" className="aj-cbtn" aria-label="أرسل صورة" onClick={() => file.current?.click()}>{Icon.camera}</button>}
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={voice.listening ? 'أسمعك…' : 'اكتب أو تكلّم…'} aria-label="سؤالك" />
        {voice.supported && (
          <button type="button" className={`aj-cbtn ${voice.listening ? 'rec' : ''}`} aria-pressed={voice.listening} aria-label={voice.listening ? 'إيقاف' : 'تكلّم'} onClick={mic}>{Icon.mic}</button>
        )}
        <button type="submit" className="aj-send" aria-label="إرسال" disabled={!text.trim() || busy}>{Icon.arrow}</button>
        <input ref={file} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { sendPhoto(e.target.files?.[0]); e.target.value = '' }} />
      </form>
    </div>
  )
}
