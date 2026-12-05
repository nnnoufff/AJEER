// Member 4 — Ask AJEER. Two modes:
//   /ask             before booking: answers from the company policy (S14). Sample answers only for now,
//                    because ChatRequest needs a rental_id (no policy-only endpoint in the contracts yet).
//   /chat/:rentalId  during a rental: quick questions use sample answers; free text goes to chat() in
//                    src/api/gateway.js (MSW fixture in mock mode) and shows clauses, "estimate" and staff hand-off.
import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { chat } from '../api/gateway.js'
import { Icon, useReveal } from '../ui/index.js'
import './chat.css'

// Sample answers. Numbers follow the sample policy: daily rate 180 SAR, deductible 2,000 SAR.
const POLICY_QA = [
  { q: 'كم نسبة التحمّل؟', a: 'التأمين شامل، ونسبة التحمّل 2,000 ريال لكل حادث تكون أنت المتسبب فيه.', clause: 'البند ٤.٢' },
  { q: 'وش المطلوب عشان أستلم السيارة؟', a: 'هوية أو إقامة سارية، ورخصة قيادة سارية، وبطاقة باسمك للتأمين المسترد.', clause: 'البند ٢.١' },
  { q: 'أقدر ألغي الحجز؟', a: 'تقدر تلغي مجاناً قبل 24 ساعة من وقت الاستلام. بعدها يُخصم يوم واحد.', clause: 'البند ٧.٣' },
]
const RENTAL_QA = [
  { q: 'أبي أمدد يومين، كم بيكلفني؟', a: 'تقريباً 360 ريال (180 ريال لليوم). لازم تبلّغ قبل 24 ساعة من موعد التسليم.', clause: 'البند ٦.١', estimate: true },
  { q: 'صار لي حادث، وش أسوي؟', a: 'تأكد إن الكل بخير، وبلّغ نجم، وصوّر السيارة من كل الجهات. لا توقّع على أي شي قبل تقرير نجم.', clause: 'البند ٥.٢' },
  { q: 'كم نسبة التحمّل؟', a: 'نسبة التحمّل في عقدك 2,000 ريال، وتدفعها فقط إذا كنت المتسبب.', clause: 'البند ٤.٢' },
]

export default function AskAjeer() {
  const { rentalId } = useParams()
  const qa = rentalId ? RENTAL_QA : POLICY_QA
  const [msgs, setMsgs] = useState([])
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const timer = useRef()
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

  const ask = async (q) => {
    q = q.trim()
    if (!q || busy) return
    setMsgs((list) => [...list, { me: true, text: q }])
    setText('')
    setBusy(true)

    const hit = qa.find((x) => x.q === q)
    if (hit || !rentalId) {
      timer.current = setTimeout(() => reply(hit
        ? { text: hit.a, clauses: [hit.clause], estimate: hit.estimate }
        : { text: 'ما لقيت جواب واضح في سياسة الشركة على هالسؤال. حوّلته لموظف الفرع وبيرد عليك.', staff: true }), 900)
      return
    }
    try {
      const r = await chat(rentalId, q)
      reply({ text: r.answer, clauses: r.clauses.map((c) => c.ref), estimate: r.is_estimate, staff: r.needs_staff })
    } catch {
      reply({ text: 'صار خطأ في الاتصال. جرّب مرة ثانية.', error: true })
    }
  }

  const asked = new Set(msgs.filter((m) => m.me).map((m) => m.text))
  const left = qa.filter((x) => !asked.has(x.q))

  return (
    <section className="aj-wrap aj-ask">
      <div className="aj-ask-head">
        <p className="aj-eyebrow" data-reveal>{rentalId ? `عقد ${rentalId}` : 'سياسة الشركة'}</p>
        <h1 className="aj-h1" data-reveal>اسأل أجير</h1>
        <p className="aj-lead" data-reveal>
          {rentalId
            ? 'الجواب من عقدك ووثيقة التأمين، مع رقم البند. إذا ما لقينا جواب، نحوّلك لموظف الفرع.'
            : 'اسأل عن التأمين والتحمّل والإلغاء قبل لا تحجز. الجواب من سياسة الشركة مع رقم البند.'}
        </p>
      </div>

      <div className="aj-chat" aria-live="polite">
        {msgs.map((m, n) => (
          <div key={n} className={`aj-msg ${m.me ? 'me' : ''}`}>
            <p>{m.text}</p>
            {m.clauses?.map((c) => <span key={c} className="aj-clause">{c}</span>)}
            {m.estimate && <span className="aj-clause">تقدير مبدئي</span>}
            {m.staff && <span className="aj-clause">محوّل لموظف الفرع</span>}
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

      <form className="aj-composer" onSubmit={(e) => { e.preventDefault(); ask(text) }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={rentalId ? 'اكتب سؤالك عن العقد…' : 'اكتب سؤالك عن السياسة…'} aria-label="سؤالك" />
        <button type="submit" className="aj-send" aria-label="إرسال" disabled={!text.trim() || busy}>{Icon.arrow}</button>
      </form>
    </section>
  )
}
