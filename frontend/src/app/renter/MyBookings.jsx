// Member 4 (Nouf) — TODO: build this page. API: myRentals() in src/api/gateway.js
import { Placeholder } from '../../ui/index.js'

export default function MyBookings() {
  return (
    <Placeholder
      owner="نوف"
      title="حجوزاتي"
      lead="حجوزاتك وحالة كل وحدة."
      todo={[
        'الحالة: بانتظار المكتب، مؤكد، نشط، بانتظار التقرير، مقفل',
        'زر الاستلام وزر الإرجاع حسب الحالة',
        'تحميل العقد وتقرير الاستلام وتقرير الإرجاع والإيصال',
      ]}
    />
  )
}
