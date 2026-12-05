// Member 4 (Nouf) — TODO: build this page. API: signup() in src/api/gateway.js
import { Placeholder } from '../ui/index.js'

export default function Signup() {
  return (
    <Placeholder
      owner="نوف"
      title="إنشاء حساب"
      lead="حساب عميل أو حساب مكتب تأجير."
      todo={[
        'اختيار نوع الحساب: عميل أو مكتب',
        'المكتب: اسم المكتب والمدينة',
        'بعد التسجيل: العميل للبحث، والمكتب للداشبورد',
      ]}
    />
  )
}
