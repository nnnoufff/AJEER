// Member 4 (Nouf) — TODO: build this page. API: createRental(), pay() in src/api/gateway.js
import { Placeholder } from '../../ui/index.js'

export default function Checkout() {
  return (
    <Placeholder
      owner="نوف"
      title="تأكيد الحجز والدفع"
      lead="ملخص الحجز قبل الدفع."
      todo={[
        'السيارة والمكتب والتواريخ والإجمالي',
        'الدفع (وهمي)',
        'بعد الدفع: الحجز بانتظار موافقة المكتب',
      ]}
    />
  )
}
