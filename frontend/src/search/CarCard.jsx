// Member 3 — one offer in the search results. Layout (UI edit by Member 4): photo, name and category, specs as icon
// chips (seats, insurance), the office, then the price per day and the total for the dates.
import { Link } from 'react-router-dom'
import { Icon } from '../ui/index.js'
import { CATEGORIES, img } from '../demo/data.js'
import { num } from '../demo/logic.js'

const daysWord = (n) => (n === 1 ? 'يوم' : n === 2 ? 'يومين' : n <= 10 ? `${n} أيام` : `${n} يوم`)
const catLabel = (id) => CATEGORIES.find((c) => c.id === id)?.label

export default function CarCard({ offer, qs = '' }) {
  const { car, office, days, total } = offer
  const t = office.terms ?? {}
  const comprehensive = t.insurance === 'comprehensive'
  return (
    <Link to={`/cars/${car.id}${qs}`} state={{ offer }} className="aj-offer">
      <div className="aj-offer-photo">
        {car.photo ? <img src={img(car.photo, 800)} alt={`${car.name} ${car.year}`} loading="lazy" /> : <span className="aj-noimg" aria-hidden="true">{Icon.car}</span>}
        {catLabel(car.cat) && <span className="aj-offer-cat">{catLabel(car.cat)}</span>}
      </div>

      <div className="aj-offer-body">
        <h3 className="aj-offer-name">{car.name} <span>{car.year}</span></h3>

        <ul className="aj-offer-specs" aria-label="المواصفات">
          <li>{Icon.seat}<span>{car.seats} مقاعد</span></li>
          <li>{Icon.shield}<span>{comprehensive ? 'تأمين شامل' : 'تأمين ضد الغير'}</span></li>
          {comprehensive && t.deductible != null && <li>{Icon.shieldCheck}<span>التحمّل حتى {num(t.deductible)}</span></li>}
        </ul>

        <p className="aj-offer-office">
          {Icon.pin}
          <span>{[office.name, office.area].filter(Boolean).join(' · ')}</span>
          {office.rating != null && <span className="aj-offer-rate">{Icon.star}{office.rating}</span>}
        </p>

        <div className="aj-offer-foot">
          <p className="aj-offer-day"><b>{num(car.price)}</b> ريال<span>/ يوم</span></p>
          <p className="aj-offer-total">
            {offer.inBudget === false && <span className="aj-offer-over">فوق ميزانيتك</span>}
            الإجمالي {num(total)} ريال · {daysWord(days)}
          </p>
        </div>
      </div>
    </Link>
  )
}
