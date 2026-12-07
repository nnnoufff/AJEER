// Member 4 — one login for both portals: phone + password (MVP, OTP later).
// Demo mode (VITE_DEMO, default): any password, the demo store's accounts. API mode: POST /auth/login.
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { Field } from '../ui/index.js'
import { useDemo } from '../demo/store.jsx'
import { config, setToken } from '../api/config.js'
import { listCompanies, login as apiLogin } from '../api/gateway.js'
import './pages.css'

export function RoleSwitch({ role, setRole }) {
  return (
    <div className="aj-seg aj-seg-full" role="group" aria-label="نوع الحساب">
      <button type="button" className={role === 'renter' ? 'on' : ''} aria-pressed={role === 'renter'} onClick={() => setRole('renter')}>عميل</button>
      <button type="button" className={role === 'office' ? 'on' : ''} aria-pressed={role === 'office'} onClick={() => setRole('office')}>مكتب تأجير</button>
    </div>
  )
}

// Back to the page that asked for a login (e.g. checkout). Only a path on this site, and only for a renter.
export const safeNext = (next, role) => (role === 'renter' && next && next.startsWith('/') && !next.startsWith('//') ? next : null)

// Arabic digits -> Latin, digits only (the gateway also accepts +966).
export const digits = (v) => v.replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/\D/g, '')

export const ERRORS = {
  invalid_login: 'رقم الجوال أو كلمة المرور غلط.',
  phone_taken: 'فيه حساب بهالرقم. ادخل من صفحة الدخول.',
  invalid_phone: 'اكتب رقم جوال صحيح.',
  office_details_missing: 'اكتب اسم المكتب والمدينة.',
}
export const errorText = (e) => ERRORS[e?.code] ?? (e?.status === 422 ? 'تأكد من البيانات: كلمة المرور 6 أحرف أو أكثر.' : 'تعذّر الاتصال بالخادم. حاول بعد شوي.')

// The office's name and city for the office pages (LoginResponse carries the company_id only).
async function officeDetails(companyId) {
  if (!companyId) return {}
  try {
    const c = (await listCompanies()).companies.find((x) => x.company_id === companyId)
    return c ? { officeName: c.name, city: c.city } : {}
  } catch {
    return {}
  }
}

export function PasswordField({ value, onChange, autoComplete }) {
  const [show, setShow] = useState(false)
  return (
    <Field label="كلمة المرور" hint={autoComplete === 'new-password' ? '6 أحرف أو أكثر' : undefined}>
      <div className="aj-pass">
        <input className="aj-input" type={show ? 'text' : 'password'} autoComplete={autoComplete} value={value} onChange={onChange} dir="ltr" />
        <button type="button" className="aj-pass-toggle" onClick={() => setShow(!show)} aria-pressed={show}>{show ? 'إخفاء' : 'إظهار'}</button>
      </div>
    </Field>
  )
}

export default function Login() {
  const [p] = useSearchParams()
  const [role, setRole] = useState(p.get('role') === 'office' ? 'office' : 'renter')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const { login } = useDemo()
  const go = useNavigate()
  const ok = phone.length >= 9 && password.length > 0

  const submit = async (e) => {
    e.preventDefault()
    if (!ok || busy) return
    setError('')
    if (config.demo) {
      login(role)
    } else {
      setBusy(true)
      try {
        const me = await apiLogin(phone, password, role)
        setToken(me.token)
        login(me.role, { ...me, ...(await officeDetails(me.company_id)) })
      } catch (err) {
        setError(errorText(err))
        return
      } finally {
        setBusy(false)
      }
    }
    go(safeNext(p.get('next'), role) ?? (role === 'office' ? '/office' : '/my/bookings'))
  }

  return (
    <div className="aj-auth">
      <h1 className="aj-h2">تسجيل الدخول</h1>
      <RoleSwitch role={role} setRole={(r) => { setRole(r); setError('') }} />
      <form className="aj-auth-form" onSubmit={submit} noValidate>
        <Field label="رقم الجوال">
          <input className="aj-input" inputMode="tel" autoComplete="tel" placeholder="05xxxxxxxx" value={phone} onChange={(e) => setPhone(digits(e.target.value))} dir="ltr" />
        </Field>
        <PasswordField value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
        {error && <p className="aj-auth-error" role="alert">{error}</p>}
        {config.demo && <p className="aj-muted aj-small">عرض تجريبي: أي كلمة مرور تدخلك.</p>}
        <button type="submit" className="aj-btn aj-btn-ink aj-btn-block" disabled={!ok || busy}>{busy ? 'جاري الدخول…' : 'دخول'}</button>
      </form>
      <p className="aj-muted aj-small aj-center">ما عندك حساب؟ <Link to={`/signup?role=${role}`} className="aj-u">سجّل</Link></p>
    </div>
  )
}
