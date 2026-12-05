// Member 4 (Nouf) — TODO: phone + OTP login for both portals (renter / office), store token, role and company_id.
// API: login() in src/api/gateway.js. Renter -> /search, office -> /office.
import { Placeholder } from '../ui/index.js'

export default function Login() {
  return (
    <Placeholder
      owner="نوف"
      title="تسجيل الدخول"
      lead="دخول العميل أو موظف المكتب برقم الجوال ورمز التحقق."
      todo={[
        'اختيار البوابة: عميل أو مكتب',
        'رقم الجوال ثم رمز التحقق (وهمي)',
        'حفظ الدور، والمكتب يروح للداشبورد',
      ]}
    />
  )
}
