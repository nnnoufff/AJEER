// Member 4 — a renter's reputation next to their booking: a level and the facts behind it.
import { Pill } from '../../ui/index.js'
import { LEVEL, reasons, useReputation } from './reputation.js'

export default function Reputation({ companyId, renterId }) {
  const rep = useReputation(companyId, renterId)
  if (!rep) return null
  const lv = LEVEL[rep.level]
  return (
    <span className="aj-rep">
      <Pill tone={lv.tone}>{lv.label}</Pill>
      <ul className="aj-small aj-muted aj-rep-list">{reasons(rep).map((t) => <li key={t}>{t}</li>)}</ul>
    </span>
  )
}
