// Member 3 (Hassan) — TODO: build this page. API: searchCars() in src/api/gateway.js, getTerms() in src/api/policy.js
import { Placeholder } from '../ui/index.js'

export default function CarDetails() {
  return (
    <Placeholder
      owner="حسن"
      title="تفاصيل السيارة"
      lead="السيارة والمكتب وملخص بنود العقد قبل الحجز."
      todo={[
        'صور السيارة ومواصفاتها والسعر لكل يوم والإجمالي',
        'ملخص بنود المكتب: التأمين، نسبة التحمّل، رسوم التأخير والوقود',
        'زر احجز يودّي لصفحة الدفع',
      ]}
    />
  )
}
