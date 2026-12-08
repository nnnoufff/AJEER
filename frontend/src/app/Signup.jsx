// Member 4 — sign up as a renter or as a rental office: name, phone, password (MVP, OTP later).
// Demo mode (VITE_DEMO, default): the demo store's accounts. API mode: POST /auth/signup.
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Field } from '../ui/index.js'
import { useDemo } from '../demo/store.jsx'
import { config, setToken } from '../api/config.js'
import { signup as apiSignup } from '../api/gateway.js'
import { digits, errorText, PasswordField, RoleSwitch, safeNext } from './Login.jsx'
import './pages.css'

export default function Signup() {
  const [p] = useSearchParams()
  const [role, setRole] = useState(p.get('role') === 'office' ? 'office' : 'renter')
  const [f, setF] = useState({ name: '', phone: '', password: '', office: '', city: 'الرياض' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const { login } = useDemo()
  const go = useNavigate()
  const ok = f.name.trim() && f.phone.length >= 9 && f.password.length >= 6 && (role === 'renter' || f.office.trim())
  const up = (k) => (e) => setF({ ...f, [k]: k === 'phone' ? digits(e.target.value) : e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    if (!ok || busy) return
    setError('')
    if (config.demo) {
      login(role)
    } else {
      setBusy(true)
      try {
        const me = await apiSignup({ role, name: f.name.trim(), phone: f.phone, password: f.password,
          companyName: role === 'office' ? f.office.trim() : null, city: role === 'office' ? f.city : null })
        setToken(me.token)
        login(me.role, role === 'office' ? { ...me, officeName: f.office.trim(), city: f.city } : me)
      } catch (err) {
        setError(errorText(err))
        return
      } finally {
        setBusy(false)
      }
    }
    go(safeNext(p.get('next'), role) ?? (role === 'office' ? '/office' : '/search'))
  }

  return (
    <div className="aj-auth">
      <h1 className="aj-h2">حساب جديد</h1>
      <RoleSwitch role={role} setRole={(r) => { setRole(r); setError('') }} />
      <form className="aj-auth-form" onSubmit={submit} noValidate>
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
        <PasswordField value={f.password} onChange={up('password')} autoComplete="new-password" />
        {error && <p className="aj-auth-error" role="alert">{error}</p>}
        <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ok || busy}>{busy ? 'جاري التسجيل…' : 'إنشاء الحساب'}</button>
      </form>
      <p className="aj-muted aj-small aj-center">عندك حساب؟ <Link to={`/login?role=${role}`} className="aj-u">ادخل</Link></p>
    </div>
  )
}
