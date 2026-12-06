// Member 2 — the company's extracted terms, and a search that answers from the policy with cited clauses.
// API: getTerms() and searchPolicy() in src/api/policy.js. Route: /policy/:companyId.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getTerms, searchPolicy } from '../api/policy.js'
import { COMPANY_ID } from '../app/routes.js'
import { Icon, PageHead, useReveal } from '../ui/index.js'
import TermsList from './TermsList.jsx'
import { errorText } from './terms.js'
import './policy.css'

const SUGGESTED = ['كم نسبة التحمّل؟', 'أقدر ألغي الحجز مجانًا؟', 'وش المستندات المطلوبة؟']

function confidenceLabel(c, hasClauses) {
  if (!hasClauses || c < 0.5) return ['ما لقينا بندًا واضحًا — يحتاج موظف', 'warn']
  return c >= 0.75 ? ['مدعوم ببند واضح', 'ok'] : ['مدعوم ببند، راجعه', '']
}

export default function PolicyView() {
  const { companyId = COMPANY_ID } = useParams()
  const [terms, setTerms] = useState(null)
  const [loadError, setLoadError] = useState(null)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState(null)
  const [asking, setAsking] = useState(false)
  const [askError, setAskError] = useState(null)
  useReveal()

  useEffect(() => {
    let live = true
    setTerms(null)
    setLoadError(null)
    getTerms(companyId)
      .then((t) => live && setTerms(t))
      .catch((e) => live && setLoadError(e))
    return () => { live = false }
  }, [companyId])

  const ask = async (q) => {
    q = q.trim()
    if (!q || asking) return
    setQuestion(q)
    setAsking(true)
    setAskError(null)
    setAnswer(null)
    try {
      setAnswer({ q, ...(await searchPolicy(companyId, q)) })
    } catch (e) {
      setAskError(errorText(e))
    } finally {
      setAsking(false)
    }
  }

  const notFound = loadError?.code === 'terms_not_found'
  const [label, tone] = answer ? confidenceLabel(answer.confidence, answer.clauses.length > 0) : []

  return (
    <>
      <PageHead
        eyebrow={`سياسة الشركة · ${companyId}`}
        title="شروط التأجير"
        lead="القيم مستخرجة من وثيقة الشركة، وكل جواب يذكر البند والصفحة اللي جا منها."
      />

      <div className="aj-wrap aj-pol aj-pol-view">
        <section className="aj-pol-ask" aria-labelledby="pol-ask-h" data-reveal>
          <h2 id="pol-ask-h" className="aj-h3">اسأل الوثيقة</h2>
          <form className="aj-pol-search" onSubmit={(e) => { e.preventDefault(); ask(question) }}>
            <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="مثلًا: كم رسوم التأخير؟" aria-label="سؤالك عن السياسة" dir="auto" />
            <button type="submit" className="aj-send" aria-label="ابحث" disabled={!question.trim() || asking}>{Icon.arrow}</button>
          </form>
          <div className="aj-pol-sugg">
            {SUGGESTED.map((s) => <button key={s} type="button" onClick={() => ask(s)} disabled={asking}>{s}</button>)}
          </div>

          <div aria-live="polite">
            {asking && (
              <p className="aj-pol-status" role="status"><span className="aj-pol-dots" aria-hidden="true"><i /><i /><i /></span>نبحث في الوثيقة…</p>
            )}
            {askError && <p className="aj-pol-error" role="alert">{askError}</p>}
            {answer && (
              <div className="aj-pol-answer">
                <span className={`aj-pol-conf ${tone}`}>{label}</span>
                <p dir="auto">{answer.answer}</p>
                {answer.clauses.map((c, n) => (
                  <blockquote key={`${c.ref}-${n}`} className="aj-pol-quote">
                    <cite><bdi>{c.ref}</bdi></cite>
                    <p dir="auto">{c.text}</p>
                  </blockquote>
                ))}
              </div>
            )}
          </div>
        </section>

        <section className="aj-pol-termsec" aria-labelledby="pol-terms-h" aria-busy={!terms && !loadError} data-reveal>
          <h2 id="pol-terms-h" className="aj-h3">الشروط المستخرجة</h2>
          {!terms && !loadError && (
            <div className="aj-pol-skel" aria-label="جاري التحميل"><i /><i /><i /><i /></div>
          )}
          {loadError && (
            <div className="aj-empty">
              <p>{errorText(loadError)}</p>
              {notFound && <Link className="aj-link" to="/policy/upload">ارفع وثيقة السياسة {Icon.arrow}</Link>}
            </div>
          )}
          {terms && <TermsList terms={terms} />}
        </section>
      </div>
    </>
  )
}
