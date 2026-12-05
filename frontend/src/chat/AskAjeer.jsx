// Member 4 — Ask AJEER. Two modes, both through chat() in src/api/gateway.js (MSW fixture in mock mode):
//   /ask             marketplace: no company -> search across offices by budget and dates, general questions.
//                    The answer can carry offers and a booking draft; the agent never books (BookingCard.jsx, TODO).
//   /chat/:rentalId  during a rental: company_id + rental_id -> answers from the contract. The renter can send a
//                    scratch photo: uploaded with stage "incident", answered with the contract cap and the clause.
//                    Informational only: it never opens a report. AJEER never estimates repair costs.
// TODO(Member 4): voice input and spoken answers with useVoice.js.
// The quick-question chips use local sample answers so the demo stays readable; free text always calls the API.
import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { chat, uploadPhoto } from '../api/gateway.js'
import { COMPANY_ID } from '../app/routes.js'
import { Icon, useReveal } from '../ui/index.js'
import './chat.css'

const VIEWS = [
  ['front', 'الأمام'], ['front_right', 'الأمام يمين'], ['right', 'اليمين'], ['rear_right', 'الخلف يمين'],
  ['rear', 'الخلف'], ['rear_left', 'الخلف يسار'], ['left', 'اليسار'], ['front_left', 'الأمام يسار'],
]

// Sample answers. Offices and numbers follow the fixtures (CO-01: daily rate 180 SAR, deductible 2,000 SAR).
const MARKET_QA = [
  { q: 'أبي سيارة عائلية بحدود 300 باليوم', a: 'لقيت لك كيا كارنفال 2024 بـ 290 ريال باليوم من مكتب الواحة، تأمين شامل ونسبة التحمّل 1,500 ريال. تبي أجهّز لك الحجز؟', clause: 'بحث في 3 مكاتب' },
  { q: 'وش الفرق بين التأمين الشامل وضد الغير؟', a: 'في الشامل تدفع عن أي ضرر جديد بحد أقصى نسبة التحمّل. في ضد الغير تدفع كامل تكلفة إصلاح السيارة. نوع التأمين مكتوب على كل سيارة قبل الحجز.', clause: 'حسب وثيقة كل مكتب' },
  { q: 'متى يتأكد حجزي؟', a: 'تدفع، وبعدها يوصل طلبك للمكتب. إذا قبله يتصدر عقد تأجير ويتأكد الحجز، وإذا رفضه يرجع لك المبلغ كامل.', clause: 'خطوات الحجز' },
]
const RENTAL_QA = [
  { q: 'أبي أمدد يومين، كم بيكلفني؟', a: '360 ريال (180 ريال لليوم). لازم تطلب التمديد قبل موعد الإرجاع بـ 24 ساعة، والمكتب يوافق حسب التوفر.', clause: 'البند ٢.٣' },
  { q: 'لو رجعت السيارة متأخر؟', a: 'يُحسب 30 ريال عن كل ساعة تأخير، من موعد الإرجاع لين يستلمها المكتب.', clause: 'البند ٢.٥' },
  { q: 'كم نسبة التحمّل؟', a: 'تأمينك شامل. عن أي ضرر جديد تدفع الأقل بين تكلفة الإصلاح ونسبة التحمّل، يعني بحد أقصى 2,000 ريال.', clause: 'البند ٤.٢' },
]

export default function AskAjeer() {
  const { rentalId } = useParams()
  const qa = rentalId ? RENTAL_QA : MARKET_QA
  const [msgs, setMsgs] = useState([])
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const [view, setView] = useState('rear')
  const timer = useRef()
  const file = useRef(null)
  const end = useRef(null)
  useReveal()

  useEffect(() => () => clearTimeout(timer.current), [])
  useEffect(() => {
    if (msgs.length) end.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [msgs, busy])

  const reply = (m) => {
    setBusy(false)
    setMsgs((list) => [...list, m])
  }

  const callApi = async (message, photoUrl = null) => {
    try {
      const r = await chat({ companyId: rentalId ? COMPANY_ID : null, rentalId: rentalId ?? null, message, photoUrl })
      reply({ text: r.answer, clauses: r.clauses.map((c) => c.ref), staff: r.needs_staff })
    } catch {
      reply({ text: 'صار خطأ في الاتصال. جرّب مرة ثانية.', error: true })
    }
  }

  const ask = (q) => {
    q = q.trim()
    if (!q || busy) return
    setMsgs((list) => [...list, { me: true, text: q }])
    setText('')
    setBusy(true)
    const hit = qa.find((x) => x.q === q)
    if (hit) {
      timer.current = setTimeout(() => reply({ text: hit.a, clauses: [hit.clause] }), 900)
      return
    }
    callApi(q)
  }

  // Scratch photo during the rental: lock it (stage "incident"), then ask about it.
  const sendPhoto = async (f) => {
    if (!f || busy) return
    const side = VIEWS.find(([v]) => v === view)[1]
    setMsgs((list) => [...list, { me: true, text: `صورة خدش — ${side}`, photo: URL.createObjectURL(f) }])
    setBusy(true)
    try {
      const rec = await uploadPhoto(rentalId, {
        stage: 'incident', view, takenAt: new Date().toISOString(), lat: 0, lng: 0, deviceId: 'web', file: f,
      }) // TODO(Member 4): real lat/lng from navigator.geolocation and a stable device id
      await callApi(`وش وضع هالخدش في ${side}؟`, rec.url)
    } catch {
      reply({ text: 'ما قدرنا نرفع الصورة. جرّب مرة ثانية.', error: true })
    }
  }

  const asked = new Set(msgs.filter((m) => m.me).map((m) => m.text))
  const left = qa.filter((x) => !asked.has(x.q))

  return (
    <section className="aj-wrap aj-ask">
      <div className="aj-ask-head">
        <p className="aj-eyebrow" data-reveal>{rentalId ? `عقد ${rentalId}` : 'كل المكاتب'}</p>
        <h1 className="aj-h1" data-reveal>اسأل أجير</h1>
        <p className="aj-lead" data-reveal>
          {rentalId
            ? 'الجواب من عقدك ووثيقة التأمين، مع رقم البند. إذا ما لقينا جواب، نحوّلك لموظف المكتب.'
            : 'قل ميزانيتك وتواريخك، ونلقى لك سيارة من كل المكاتب. واسأل عن التأمين والحجز قبل لا تحجز.'}
        </p>
      </div>

      <div className="aj-chat" aria-live="polite">
        {msgs.map((m, n) => (
          <div key={n} className={`aj-msg ${m.me ? 'me' : ''}`}>
            {m.photo && <img src={m.photo} alt="" className="aj-msg-photo" />}
            <p>{m.text}</p>
            {m.clauses?.map((c) => <span key={c} className="aj-clause">{c}</span>)}
            {m.staff && <span className="aj-clause">محوّل لموظف المكتب</span>}
          </div>
        ))}
        {busy && <div className="aj-msg"><span className="aj-dots" aria-label="يكتب"><i /><i /><i /></span></div>}
        <div ref={end} />
      </div>

      {left.length > 0 && (
        <div className="aj-sugg" data-reveal>
          {left.map((x) => <button key={x.q} type="button" onClick={() => ask(x.q)}>{x.q}</button>)}
        </div>
      )}

      {rentalId && (
        <div className="aj-photo-row">
          <label>
            <span className="aj-muted aj-small">جهة الخدش</span>
            <select value={view} onChange={(e) => setView(e.target.value)}>
              {VIEWS.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
            </select>
          </label>
          <button type="button" className="aj-btn aj-btn-ghost" onClick={() => file.current?.click()} disabled={busy}>أرسل صورة خدش</button>
          <input ref={file} type="file" accept="image/*" capture="environment" hidden
            onChange={(e) => { sendPhoto(e.target.files?.[0]); e.target.value = '' }} />
          <p className="aj-muted aj-small">للمعلومية فقط: نعطيك أقصى ما تتحمّله حسب عقدك مع البند، وما ينفتح أي تقرير.</p>
        </div>
      )}

      <form className="aj-composer" onSubmit={(e) => { e.preventDefault(); ask(text) }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={rentalId ? 'اكتب سؤالك عن العقد…' : 'مثلاً: أبي سيارة بـ 200 باليوم من بكرة…'} aria-label="سؤالك" />
        <button type="submit" className="aj-send" aria-label="إرسال" disabled={!text.trim() || busy}>{Icon.arrow}</button>
      </form>
    </section>
  )
}
