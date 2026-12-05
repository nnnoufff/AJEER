// Member 4 — temporary page body until the owner builds the page: shows the owner and what the page will do.
import { useReveal } from './hooks.js'
import { PageHead } from './Shell.jsx'

export function Placeholder({ owner, title, lead, todo = [] }) {
  useReveal()
  return (
    <>
      <PageHead eyebrow={`قيد البناء — ${owner}`} title={title} lead={lead} />
      <section className="aj-wrap">
        <ul className="aj-todo" data-reveal>
          {todo.map((t) => <li key={t}>{t}</li>)}
        </ul>
      </section>
    </>
  )
}
