// Member 4 — the suggested deposit next to a booking request: a slider the office can move, starting at the suggestion.
import { useState } from 'react'
import { num } from '../../demo/logic.js'
import { useDeposit } from './deposit.js'

const WHY = { trusted: 'خصم لأن سجله جيد', new: 'المبلغ القياسي للفئة', watch: 'زيادة بسبب سجله السابق' }

export default function Deposit({ companyId, booking }) {
  const dep = useDeposit(companyId, booking)
  const [picked, setPicked] = useState(null)
  if (!dep) return null
  const value = picked ?? dep.suggested_sar
  const pct = dep.adjustment_pct
  return (
    <span className="aj-dep">
      <label className="aj-small aj-muted" htmlFor={`dep-${booking.id}`}>الضمان المقترح</label>
      <b className="num">{num(value)} ريال</b>
      <input id={`dep-${booking.id}`} type="range" min={dep.min_sar} max={dep.max_sar} step="50" value={value}
        aria-valuetext={`${num(value)} ريال`} onChange={(e) => setPicked(Number(e.target.value))} />
      <span className="aj-small aj-muted">
        {WHY[dep.level]}{pct ? ` (${pct > 0 ? '+' : '−'}${Math.abs(pct)}٪ من ${num(dep.base_sar)})` : ''}
        {picked != null && picked !== dep.suggested_sar && <button type="button" className="aj-dep-reset" onClick={() => setPicked(null)}> رجّع المقترح</button>}
      </span>
    </span>
  )
}
