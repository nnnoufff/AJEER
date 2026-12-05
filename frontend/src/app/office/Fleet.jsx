// Member 4 (Nouf) — TODO: build this page. API: companyCars(), addCar(), setCarStatus() in src/api/gateway.js
import { Placeholder } from '../../ui/index.js'

export default function Fleet() {
  return (
    <Placeholder
      owner="نوف"
      title="الأسطول"
      lead="سيارات المكتب وأسعارها وحالتها."
      todo={[
        'قائمة السيارات مع الحالة',
        'إضافة سيارة وتعديل السعر',
        'تحويل سيارة للصيانة أو متاحة',
      ]}
    />
  )
}
