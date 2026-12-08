// Member 4 — one header for the rental's own pages (pickup, return, report): back to my bookings, the car card with
// the journey steps (the landing page's white card), then a short title. Replaces the long eyebrow + lead.
import { Link } from 'react-router-dom'
import { Icon, Pill, Progress } from '../ui/index.js'
import { fRange, JOURNEY, journeyStep, STATUS } from '../demo/logic.js'
import { img } from '../demo/data.js'
import { useCarPhoto } from './carPhoto.js'
import { ROUTES } from './routes.js'
import './flow.css'

export default function FlowHead({ rental, title, lead, children }) {
  const photo = useCarPhoto(rental?.company_id, rental?.car_id)
  const st = rental && (STATUS[rental.status] ?? { label: rental.status, tone: '' })
  return (
    <section className="aj-wrap aj-flowhead">
      <Link to={ROUTES.myBookings} className="aj-back">{Icon.back} حجوزاتي</Link>
      {rental && (
        <div className="aj-flowcar">
          {photo ? <img src={img(photo, 300)} alt="" /> : <span className="aj-flowcar-i" aria-hidden="true">{Icon.car}</span>}
          <div className="aj-flowcar-t">
            <b>{rental.car_make} {rental.car_model} {rental.car_year}</b>
            <span>{rental.company_name} · {fRange(rental.start_at, rental.end_at)}</span>
          </div>
          <Pill tone={st.tone}>{st.label}</Pill>
          <Progress steps={JOURNEY} at={journeyStep(rental)} rejected={['rejected', 'cancelled'].includes(rental.status)} />
        </div>
      )}
      <h1 className="aj-h2">{title}</h1>
      {lead && <p className="aj-flowhead-lead">{lead}</p>}
      {children}
    </section>
  )
}
