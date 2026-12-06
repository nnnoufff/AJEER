// Member 4 — one login for both portals: phone, then a 4-digit code (demo: any code).
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Field } from '../ui/index.js'
import { useDemo } from '../demo/store.jsx'
import './pages.css'

export function RoleSwitch({ role, setRole }) {
  return (
    <div className="aj-seg aj-seg-full" role="group" aria-label="نوع الحساب">
      <button type="button" className={role === 'renter' ? 'on' : ''} aria-pressed={role === 'renter'} onClick={() => setRole('renter')}>عميل</button>
      <button type="button" className={role === 'office' ? 'on' : ''} aria-pressed={role === 'office'} onClick={() => setRole('office')}>مكتب تأجير</button>
    </div>
  )
}

export function OtpStep({ phone, onDone }) {
  const [code, setCode] = useState('')
  return (
    <form className="aj-auth-form" onSubmit={(e) => { e.preventDefault(); if (code.length === 4) onDone() }}>
      <p className="aj-muted">أرسلنا رمز لـ <span dir="ltr">{phone}</span></p>
      <Field label="رمز التحقق" hint="تجريبي: أي 4 أرقام">
        <input className="aj-input aj-otp" inputMode="numeric" autoComplete="one-time-code" maxLength={4} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} autoFocus dir="ltr" />
      </Field>
      <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={code.length !== 4}>دخول</button>
    </form>
  )
}

export default function Login() {
  const [p] = useSearchParams()
  const [role, setRole] = useState(p.get('role') === 'office' ? 'office' : 'renter')
  const [phone, setPhone] = useState('')
  const [step, setStep] = useState('phone')
  const { login } = useDemo()
  const go = useNavigate()
  const done = () => { login(role); go(role === 'office' ? '/office' : '/my/bookings') }

  return (
    <div className="aj-auth">
      <h1 className="aj-h2">تسجيل الدخول</h1>
      <RoleSwitch role={role} setRole={setRole} />
      {step === 'phone' ? (
        <form className="aj-auth-form" onSubmit={(e) => { e.preventDefault(); if (phone.length >= 9) setStep('otp') }}>
          <Field label="رقم الجوال">
            <input className="aj-input" inputMode="tel" autoComplete="tel" placeholder="05xxxxxxxx" value={phone} onChange={(e) => setPhone(e.target.value.replace(/\D/g, ''))} dir="ltr" />
          </Field>
          <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={phone.length < 9}>أرسل الرمز</button>
        </form>
      ) : <OtpStep phone={phone} onDone={done} />}
      <p className="aj-muted aj-small aj-center">ما عندك حساب؟ <Link to={`/signup?role=${role}`} className="aj-u">سجّل</Link></p>
    </div>
  )
}
