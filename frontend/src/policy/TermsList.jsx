// Member 2 — extracted PolicyTerms: values, exclusions and the clauses they came from.
import { useState } from 'react'
import { Icon } from '../ui/index.js'
import { EXCLUSIONS, TERM_ROWS } from './terms.js'

export default function TermsList({ terms }) {
  const [open, setOpen] = useState(-1)
  const missing = TERM_ROWS.filter((r) => terms[r.key] == null).length

  return (
    <div className="aj-pol-terms">
      <dl className="aj-pol-dl">
        {TERM_ROWS.map((r) => (
          <div key={r.key} className={terms[r.key] == null ? 'unknown' : ''}>
            <dt className="aj-muted">{r.label}</dt>
            <dd>{terms[r.key] == null ? 'غير مذكور في الوثيقة' : r.fmt(terms[r.key])}</dd>
          </div>
        ))}
      </dl>
      {missing > 0 && (
        <p className="aj-muted aj-small">«غير مذكور» يعني إن الوثيقة ما تذكر القيمة صراحة، فما نخمّنها.</p>
      )}

      <h2 className="aj-h4 aj-pol-sub">استثناءات التأمين</h2>
      {terms.exclusions?.length ? (
        <ul className="aj-pol-chips">
          {terms.exclusions.map((x) => <li key={x}>{EXCLUSIONS[x] ?? x}</li>)}
        </ul>
      ) : (
        <p className="aj-muted">ما لقينا استثناءات مذكورة صراحة.</p>
      )}

      {terms.clauses?.length > 0 && (
        <>
          <h2 className="aj-h4 aj-pol-sub">البنود المصدر</h2>
          <ul className="aj-acc">
            {terms.clauses.map((c, n) => (
              <li key={`${c.ref}-${n}`} className={open === n ? 'open' : ''}>
                <button type="button" aria-expanded={open === n} onClick={() => setOpen(open === n ? -1 : n)}>
                  <span><bdi>{c.ref}</bdi></span>
                  <span />
                  <span className="aj-acc-i">{Icon.plus}</span>
                </button>
                <div className="aj-acc-body"><p dir="auto">{c.text}</p></div>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}
