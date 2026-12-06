// Member 2 — an office's terms as the renter and the agent see them: key numbers first, then the clauses.
import { num } from '../demo/logic.js'

const CLAUSES = [['damage', 'الأضرار'], ['late', 'التأخير'], ['fuel', 'الوقود'], ['km', 'الكيلومترات'], ['extend', 'التمديد'], ['cancel', 'الإلغاء'], ['drivers', 'السائقين']]

export const keyTerms = (t) => [
  ['التأمين', t.insurance === 'comprehensive' ? 'شامل' : 'ضد الغير'],
  ['أقصى مبلغ عن الضرر', t.insurance === 'comprehensive' ? `${num(t.deductible)} ريال` : 'كامل التكلفة'],
  ['التأخير', `${t.lateFeeHour} ريال / ساعة`],
  ['الوقود', `${t.fuelFeeEighth} ريال / ثُمن`],
  ['الكيلومترات', `${t.kmPerDay} كم / يوم`],
  ['أقل عمر', `${t.minAge} سنة`],
]

export default function Terms({ terms }) {
  return (
    <>
      <dl className="aj-terms">
        {keyTerms(terms).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>
      <ul className="aj-clauses">
        {CLAUSES.map(([k, label]) => (
          <li key={k}><span className="aj-clauses-k">{label}<b>{terms.clauses[k].ref}</b></span><p>{terms.clauses[k].text}</p></li>
        ))}
      </ul>
    </>
  )
}
