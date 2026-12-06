// Member 2 — an office's public terms page (linked from each car).
import { Link, useParams } from 'react-router-dom'
import { officeOf } from '../demo/logic.js'
import { Empty, Icon, Rating } from '../ui/index.js'
import Terms from './Terms.jsx'
import './policy.css'

export default function PolicyView() {
  const { companyId } = useParams()
  const office = officeOf(companyId)
  if (!office) return <div className="aj-wrap aj-section"><Empty title="المكتب غير موجود" action={<Link to="/search" className="aj-btn aj-btn-ink">السيارات</Link>} /></div>
  return (
    <div className="aj-wrap aj-section aj-policy">
      <Link to={`/search`} className="aj-back">{Icon.back} السيارات</Link>
      <p className="aj-eyebrow">{office.city} · {office.area} · <Rating value={office.rating} trips={office.trips} /></p>
      <h1 className="aj-h2">شروط {office.name}</h1>
      <p className="aj-muted">من وثيقة المكتب. أجير يحسب أي مبلغ بعد الإرجاع من هذي الشروط فقط.</p>
      <Terms terms={office.terms} />
    </div>
  )
}
