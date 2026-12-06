// Member 4 — sign up as a renter or as a rental office.
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Field } from '../ui/index.js'
import { useDemo } from '../demo/store.jsx'
import { OtpStep, RoleSwitch } from './Login.jsx'
import './pages.css'

export default function Signup() {
  const [p] = useSearchParams()
  const [role, setRole] = useState(p.get('role') === 'office' ? 'office' : 'renter')
  const [f, setF] = useState({ name: '', phone: '', office: '', city: 'الرياض' })
  const [step, setStep] = useState('form')
  const { login } = useDemo()
  const go = useNavigate()
  const ok = f.name && f.phone.length >= 9 && (role === 'renter' || f.office)
  const up = (k) => (e) => setF({ ...f, [k]: k === 'phone' ? e.target.value.replace(/\D/g, '') : e.target.value })

  return (
    <div className="aj-auth">
      <h1 className="aj-h2">حساب جديد</h1>
      <RoleSwitch role={role} setRole={setRole} />
      {step === 'form' ? (
        <form className="aj-auth-form" onSubmit={(e) => { e.preventDefault(); if (ok) setStep('otp') }}>
          {role === 'office' && (
            <>
              <Field label="اسم المكتب"><input className="aj-input" value={f.office} onChange={up('office')} /></Field>
              <Field label="المدينة">
                <select className="aj-input" value={f.city} onChange={up('city')}>{['الرياض', 'جدة', 'الدمام'].map((c) => <option key={c}>{c}</option>)}</select>
              </Field>
            </>
          )}
          <Field label={role === 'office' ? 'اسم المسؤول' : 'الاسم'}><input className="aj-input" autoComplete="name" value={f.name} onChange={up('name')} /></Field>
          <Field label="رقم الجوال"><input className="aj-input" inputMode="tel" autoComplete="tel" placeholder="05xxxxxxxx" value={f.phone} onChange={up('phone')} dir="ltr" /></Field>
          <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ok}>متابعة</button>
        </form>
      ) : <OtpStep phone={f.phone} onDone={() => { login(role); go(role === 'office' ? '/office' : '/search') }} />}
      <p className="aj-muted aj-small aj-center">عندك حساب؟ <Link to={`/login?role=${role}`} className="aj-u">ادخل</Link></p>
    </div>
  )
}
