// Member 2 — staff upload the company policy (PDF, scan or photo) and review the extracted terms.
// API: uploadPolicy() in src/api/policy.js. The policy belongs to the company (company_id), shared by all branches.
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { uploadPolicy } from '../api/policy.js'
import { COMPANY_ID } from '../app/routes.js'
import { Icon, PageHead, useReveal } from '../ui/index.js'
import TermsList from './TermsList.jsx'
import { ACCEPT, MAX_MB, errorText } from './terms.js'
import './policy.css'

const size = (b) => (b > 1024 * 1024 ? `${(b / 1024 / 1024).toFixed(1)} ميجابايت` : `${Math.max(1, Math.round(b / 1024))} كيلوبايت`)

export default function PolicyUpload() {
  const [file, setFile] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [drag, setDrag] = useState(false)
  const input = useRef(null)
  useReveal()

  const pick = (f) => {
    setResult(null)
    setError(null)
    if (!f) return
    const ext = `.${f.name.split('.').pop().toLowerCase()}`
    if (!ACCEPT.split(',').includes(ext)) return setError(errorText({ code: 'unsupported_file' }))
    if (f.size > MAX_MB * 1024 * 1024) return setError(errorText({ code: 'file_too_large' }))
    if (f.size === 0) return setError(errorText({ code: 'empty_file' }))
    setFile(f)
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!file || busy) return
    setBusy(true)
    setError(null)
    try {
      setResult(await uploadPolicy(COMPANY_ID, file))
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead
        eyebrow={`سياسة الشركة · ${COMPANY_ID}`}
        title="رفع وثيقة السياسة"
        lead="ارفع شروط التأجير مرة وحدة للشركة، وتنطبق على كل الفروع. نقرأ الوثيقة بالعربي والإنجليزي، ونستخرج الشروط مع رقم البند والصفحة."
      />

      <div className="aj-wrap aj-pol">
        <form className="aj-pol-upload" onSubmit={submit} aria-busy={busy} data-reveal>
          <label
            className={`aj-pol-drop ${drag ? 'drag' : ''} ${file ? 'has' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files?.[0]) }}
          >
            <input ref={input} type="file" accept={ACCEPT} className="aj-pol-file" disabled={busy}
              onChange={(e) => { pick(e.target.files?.[0]); e.target.value = '' }} />
            <span className="aj-pol-drop-icon" aria-hidden="true">{Icon.plus}</span>
            {file ? (
              <span><strong dir="auto">{file.name}</strong><br /><span className="aj-muted aj-small">{size(file.size)} · اضغط لتغيير الملف</span></span>
            ) : (
              <span><strong>اختر ملف الوثيقة أو اسحبه هنا</strong><br /><span className="aj-muted aj-small">PDF أو صورة أو ملف نصي، حتى {MAX_MB} ميجابايت</span></span>
            )}
          </label>

          <div className="aj-actions">
            <button type="submit" className="aj-btn aj-btn-ink" disabled={!file || busy}>
              {busy ? 'نقرأ الوثيقة…' : 'ارفع واستخرج الشروط'}
            </button>
            {file && !busy && (
              <button type="button" className="aj-btn aj-btn-ghost" onClick={() => { setFile(null); setResult(null); setError(null) }}>إلغاء</button>
            )}
          </div>

          {busy && (
            <p className="aj-pol-status" role="status">
              <span className="aj-pol-dots" aria-hidden="true"><i /><i /><i /></span>
              نقرأ النص ونستخرج البنود. الوثائق الممسوحة ضوئيًا قد تاخذ دقيقة أو أكثر.
            </p>
          )}
          {error && <p className="aj-pol-error" role="alert">{error}</p>}
        </form>

        {result && (
          <section className="aj-pol-result" aria-labelledby="pol-result-h">
            <div className="aj-note" role="status">
              <p>تم رفع الوثيقة (رقم {result.policy_id}). راجع القيم تحت مقابل الوثيقة الأصلية قبل الاعتماد عليها.</p>
            </div>
            <h2 id="pol-result-h" className="aj-h3 aj-pol-sub">الشروط المستخرجة</h2>
            <TermsList terms={result.terms} />
            <Link className="aj-link" to={`/policy/${encodeURIComponent(result.company_id)}`}>
              افتح صفحة السياسة واسأل عنها {Icon.arrow}
            </Link>
          </section>
        )}
      </div>
    </>
  )
}
