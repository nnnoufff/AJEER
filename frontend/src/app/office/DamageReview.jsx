// Member 4 (Nouf) — TODO: build this page. API: getReport(), reviewDamage(), approveReport() in src/api/gateway.js
import { Placeholder } from '../../ui/index.js'

export default function DamageReview() {
  return (
    <Placeholder
      owner="نوف"
      title="مراجعة الأضرار"
      lead="صور الاستلام والإرجاع جنب بعض، والأضرار معلّمة."
      todo={[
        'لكل ضرر: صورة الاستلام وصورة الإرجاع مع تعليم الضرر (نتيجة سليمان)',
        'تأكيد أو رفض، وإدخال تكلفة الإصلاح للضرر المؤكد',
        'التحقق من العداد والوقود',
        'اعتماد التقرير، واختيار حالة السيارة: متاحة أو صيانة',
      ]}
    />
  )
}
