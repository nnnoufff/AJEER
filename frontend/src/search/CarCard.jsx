// Member 3 — one offer in the search results (and in Ask AJEER).
import { Link } from 'react-router-dom'
import { Icon, Rating } from '../ui/index.js'
import { img } from '../demo/data.js'
import { insuranceLine, num } from '../demo/logic.js'

export default function CarCard({ offer, qs = '' }) {
  const { car, office, days, total } = offer
  return (
    <Link to={`/cars/${car.id}${qs}`} state={{ offer }} className="aj-offer">
      <div className="aj-offer-photo">
        {car.photo ? <img src={img(car.photo, 800)} alt={`${car.name} ${car.year}`} loading="lazy" /> : <span className="aj-noimg" aria-hidden="true">{Icon.car}</span>}
      </div>
      <div className="aj-offer-body">
        <div className="aj-offer-top">
          <h3 className="aj-h4">{car.name} <span className="aj-muted">{car.year}</span></h3>
          {office.rating != null && <Rating value={office.rating} />}
        </div>
        <p className="aj-muted aj-small">{[office.name, office.area, `${car.seats} مقاعد`].filter(Boolean).join(' · ')}</p>
        <p className="aj-offer-ins">{insuranceLine(office.terms)}</p>
        {offer.inBudget === false && <p className="aj-offer-over aj-small">فوق ميزانيتك</p>}
        <div className="aj-offer-price">
          <span><b>{num(car.price)}</b> ريال/يوم</span>
          <span className="aj-muted aj-small">{num(total)} ريال لـ {days} {days === 1 ? 'يوم' : days === 2 ? 'يومين' : 'أيام'}</span>
        </div>
      </div>
    </Link>
  )
}
