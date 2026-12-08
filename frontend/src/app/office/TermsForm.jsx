// Member 4 — the office enters its own terms: insurance type, deductible, minimum driver age. No document needed.
// Until it does, AJEER applies the TGA regulation's minimum (third-party insurance, no deductible): app/terms.py.
import { useEffect, useState } from 'react'
import { saveTermsForm, termsForm } from '../../api/gateway.js'

export default function TermsForm({ companyId, onSaved, toast }) {
  const [source, setSource] = useState(null) // 'office' | 'tga'
  const [kind, setKind] = useState('comprehensive')
  const [deductible, setDeductible] = useState('')
  const [minAge, setMinAge] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    termsForm(companyId).then(({ form, source: src }) => {
      setSource(src)
      if (form) {
        setKind(form.insurance_type)
        setDeductible(form.deductible_sar ?? '')
        setMinAge(form.min_driver_age ?? '')
      }
    }).catch(() => setSource(null))
  }, [companyId])

  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      const terms = await saveTermsForm(companyId, {
        insuranceType: kind,
        deductible: kind === 'comprehensive' ? Number(deductible) : null,
        minAge: minAge === '' ? null : Number(minAge),
      })
      setSource('office')
      onSaved(terms)
      toast('انحفظت شروطك. الحجوزات الجديدة تمشي عليها')
    } catch (err) {
      toast(err.code === 'deductible_missing' ? 'اكتب نسبة التحمل من وثيقة التأمين' : 'ما انحفظت. جرّب مرة ثانية')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="aj-card aj-terms-form" onSubmit={save}>
      <div className="aj-card-h">
        <h2 className="aj-h4">التأمين وشروط المستأجر</h2>
      </div>
      {source === 'tga' && (
        <p className="aj-small aj-muted">
          ما عبّيت شروطك للحين، فنطبّق الحد الأدنى في لائحة الهيئة: تأمين ضد الغير وبدون نسبة تحمل.
        </p>
      )}
      <div className="aj-seg" role="radiogroup" aria-label="نوع التأمين">
        {[['comprehensive', 'شامل'], ['third_party', 'ضد الغير']].map(([k, label]) => (
          <button key={k} type="button" role="radio" aria-checked={kind === k} className={kind === k ? 'on' : ''} onClick={() => setKind(k)}>{label}</button>
        ))}
      </div>
      <div className="aj-terms-grid">
        {kind === 'comprehensive' && (
          <label className="aj-field">
            <span className="aj-field-l">نسبة التحمل (ريال لكل حادث)</span>
            <input className="aj-input num" type="number" inputMode="numeric" min="0" required value={deductible} onChange={(e) => setDeductible(e.target.value)} />
            <span className="aj-field-h">نفس المكتوب في وثيقة التأمين</span>
          </label>
        )}
        <label className="aj-field">
          <span className="aj-field-l">أقل عمر للمستأجر</span>
          <input className="aj-input num" type="number" inputMode="numeric" min="18" max="80" value={minAge} onChange={(e) => setMinAge(e.target.value)} placeholder="اختياري" />
        </label>
      </div>
      <button type="submit" className="aj-btn aj-btn-ink" disabled={busy}>{busy ? 'جاري الحفظ…' : 'احفظ'}</button>
    </form>
  )
}
