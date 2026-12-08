// Member 2 — office terms: current terms, and uploading a new policy document.
// Upload reads the document and extracts the key numbers and clauses (simulated here); the office confirms them.
import { useRef, useState } from 'react'
import { config } from '../api/config.js'
import { useDemo } from '../demo/store.jsx'
import { officeOf } from '../demo/logic.js'
import { Icon, Modal } from '../ui/index.js'
import PolicyUploadApi from './PolicyUploadApi.jsx'
import Terms, { keyTerms } from './Terms.jsx'
import './policy.css'

const STEPS = ['قراءة الوثيقة', 'استخراج البنود', 'تجهيز الشروط']

function Upload({ office, onClose, onDone }) {
  const [file, setFile] = useState(null)
  const [step, setStep] = useState(-1)
  const input = useRef(null)
  const start = (name) => {
    setFile(name)
    STEPS.forEach((_, i) => setTimeout(() => setStep(i + 1), 700 * (i + 1)))
    setStep(0)
  }
  const done = step >= STEPS.length
  return (
    <Modal title="رفع وثيقة جديدة" onClose={onClose} wide>
      {!file ? (
        <>
          <button type="button" className="aj-drop" onClick={() => input.current?.click()}>
            {Icon.upload}<b>اختر ملف الوثيقة</b><span className="aj-muted aj-small">PDF أو صورة</span>
          </button>
          <input ref={input} type="file" accept="application/pdf,image/*" hidden onChange={(e) => e.target.files?.[0] && start(e.target.files[0].name)} />
          <button type="button" className="aj-btn aj-btn-ghost aj-btn-block" onClick={() => start('وثيقة-تجريبية.pdf')}>جرّب بوثيقة تجريبية</button>
        </>
      ) : !done ? (
        <ol className="aj-steps-load">
          <li className="aj-muted aj-small">{Icon.doc} {file}</li>
          {STEPS.map((s, i) => <li key={s} className={i < step ? 'done' : i === step ? 'now' : ''}><span>{i < step ? Icon.check : <i />}</span>{s}</li>)}
        </ol>
      ) : (
        <>
          <p className="aj-small aj-muted">راجع الأرقام قبل التأكيد. أي رقم غلط عدّله في الوثيقة وارفعها من جديد.</p>
          <dl className="aj-terms">{keyTerms(office.terms).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
          <p className="aj-small">{Icon.check} لقينا 7 بنود: الأضرار، التأخير، الوقود، الكيلومترات، التمديد، الإلغاء، السائقين.</p>
          <button type="button" className="aj-btn aj-btn-ink aj-btn-block" onClick={onDone}>تأكيد الشروط</button>
        </>
      )}
    </Modal>
  )
}

export default function PolicyUpload() {
  return config.demo ? <PolicyUploadDemo /> : <PolicyUploadApi />
}

function PolicyUploadDemo() {
  const { session, toast } = useDemo()
  const office = officeOf(session?.office ?? 'CO-01')
  const [open, setOpen] = useState(false)
  return (
    <div className="aj-policy">
      <div className="aj-title-row">
        <div>
          <h1 className="aj-h2">شروط المكتب</h1>
        </div>
        <button type="button" className="aj-btn aj-btn-ink" onClick={() => setOpen(true)}>{Icon.upload} رفع وثيقة جديدة</button>
      </div>
      <div className="aj-card"><Terms terms={office.terms} /></div>
      {open && <Upload office={office} onClose={() => setOpen(false)} onDone={() => { setOpen(false); toast('تم تحديث الشروط') }} />}
    </div>
  )
}
