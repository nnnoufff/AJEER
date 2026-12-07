// Member 2 (wired to the gateway by Member 4) — the terms AJEER charges by: the office's own form (insurance,
// deductible, minimum age), an optional policy document, and the TGA regulation's minimum underneath (app/terms.py).
import { useEffect, useRef, useState } from 'react'
import { companyTerms, uploadCompanyPolicy } from '../api/gateway.js'
import TermsForm from '../app/office/TermsForm.jsx'
import { useDemo } from '../demo/store.jsx'
import { Empty, Icon } from '../ui/index.js'
import TermsList from './TermsList.jsx'
import { ACCEPT, errorText, MAX_MB } from './terms.js'
import './policy.css'

export default function PolicyUploadApi() {
  const { session, toast } = useDemo()
  const companyId = session?.office ?? 'CO-01'
  const [terms, setTerms] = useState(null)
  const [state, setState] = useState('loading') // loading | ready | none | error | uploading
  const input = useRef(null)

  useEffect(() => {
    companyTerms(companyId).then((t) => { setTerms(t); setState('ready') })
      .catch((e) => setState(e.status === 404 || e.status === 502 ? 'none' : 'error'))
  }, [companyId])

  const onFile = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (file.size > MAX_MB * 1024 * 1024) return toast(errorText({ code: 'file_too_large' }))
    const before = state
    setState('uploading')
    try {
      const r = await uploadCompanyPolicy(companyId, file)
      setTerms(r.terms)
      setState('ready')
      toast('تحدّثت الشروط')
    } catch (err) {
      setState(before)
      toast(errorText(err))
    }
  }

  return (
    <div className="aj-policy">
      <div className="aj-title-row">
        <h1 className="aj-h2">شروط المكتب</h1>
        <button type="button" className="aj-btn aj-btn-ghost" disabled={state === 'uploading'} onClick={() => input.current?.click()}>
          {Icon.upload} {state === 'uploading' ? 'جاري القراءة…' : 'ارفع عقدك (اختياري)'}
        </button>
        <input ref={input} type="file" accept={ACCEPT} hidden onChange={onFile} />
      </div>
      <TermsForm companyId={companyId} onSaved={(t) => { setTerms(t); setState('ready') }} toast={toast} />
      {state === 'loading' && <p className="aj-muted" role="status">جاري التحميل…</p>}
      {state === 'error' && <Empty title="تعذّر تحميل الشروط" />}
      {state === 'none' && <Empty title="ما فيه شروط" />}
      {terms && state !== 'loading' && <div className="aj-card"><TermsList terms={terms} /></div>}
    </div>
  )
}
