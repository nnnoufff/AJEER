// Member 4 (Nouf) — TODO: build this page. API: companyRentals(), acceptRental(), rejectRental() in src/api/gateway.js
import { Placeholder } from '../../ui/index.js'

export default function Bookings() {
  return (
    <Placeholder
      owner="نوف"
      title="الحجوزات"
      lead="الطلبات والحجوزات القادمة والحالية."
      todo={[
        'الطلبات الجديدة: قبول (يتصدر عقد تأجير) أو رفض (يرجع المبلغ)',
        'الحجوزات القادمة والحالية والمقفلة',
      ]}
    />
  )
}
