// Login — Member 4. Phone + OTP (mocked), then role.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { login } from '../api/gateway.js'
import { Button, Eyebrow } from '../ui/index.js'
import { useSession } from './session.jsx'
import './login.css'

export default function Login() {
  const { setSession } = useSession()
  const navigate = useNavigate()
  const [step, setStep] = useState('phone')
  const [phone, setPhone] = useState('')
  const [otp, setOtp] = useState('')
  const [role, setRole] = useState('staff')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    if (step === 'phone') return setStep('otp')
    setBusy(true)
    try {
      const res = await login(phone, otp)
      setSession({ token: res.token, role, userId: res.user_id })
      navigate(role === 'renter' ? '/chat/R-2026-0412' : '/dashboard')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login">
      <section className="login-form rise">
        <Eyebrow index="00">تسجيل الدخول</Eyebrow>
        <h1>ادخل برقم جوالك</h1>
        <p className="muted">نرسل لك رمز تحقق لمرة واحدة.</p>

        <form onSubmit={submit} className="login-fields">
          <div className="role-pick" role="radiogroup" aria-label="أدخل بصفتي">
            {[
              ['staff', 'موظف فرع'],
              ['renter', 'مستأجر'],
            ].map(([value, label]) => (
              <label key={value} className={role === value ? 'on' : ''}>
                <input type="radio" name="role" value={value} checked={role === value} onChange={() => setRole(value)} />
                {label}
              </label>
            ))}
          </div>

          <label className="field">
            <span>رقم الجوال</span>
            <input
              type="tel" inputMode="numeric" dir="ltr" placeholder="05XXXXXXXX" required
              value={phone} onChange={(e) => setPhone(e.target.value)} disabled={step === 'otp'}
            />
          </label>

          {step === 'otp' && (
            <label className="field rise">
              <span>رمز التحقق</span>
              <input type="text" inputMode="numeric" dir="ltr" placeholder="••••" required autoFocus value={otp} onChange={(e) => setOtp(e.target.value)} />
            </label>
          )}

          <Button type="submit" variant="primary" disabled={busy}>
            {step === 'phone' ? 'أرسل الرمز' : 'دخول'} <ArrowLeft size={16} aria-hidden="true" />
          </Button>
        </form>
      </section>

      <aside className="login-hero" aria-hidden="true">
        <span className="login-kicker">أجير · فحص ومخالصة سيارات التأجير</span>
        <p className="login-headline">
          حالة السيارة،
          <br />
          موثقة قبل
          <br />
          ما تختلفون عليها.
        </p>
        <ul className="login-points">
          <li><span className="num">8</span> زوايا مقفلة عند الاستلام</li>
          <li>مقارنة قبل وبعد بالذكاء الاصطناعي</li>
          <li>مخالصة حسب نوع التأمين وبنود العقد</li>
        </ul>
      </aside>
    </div>
  )
}
