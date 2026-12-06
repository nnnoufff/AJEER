// Member 4 — Ask AJEER full page. /ask: search across offices. /chat/:rentalId: answers from the rental's contract.
import { useParams } from 'react-router-dom'
import ChatPanel from './ChatPanel.jsx'

export default function AskAjeer() {
  const { rentalId } = useParams()
  const ctx = rentalId ? { mode: 'rental', rentalId } : { mode: 'market' }
  return (
    <section className="aj-wrap aj-ask">
      <p className="aj-eyebrow">{rentalId ? `عقد ${rentalId}` : 'كل المكاتب'}</p>
      <h1 className="aj-h2">اسأل أجير</h1>
      <p className="aj-muted">اكتب أو تكلّم. الأرقام محسوبة من شروط كل مكتب، ومع كل جواب رقم البند.</p>
      <ChatPanel key={rentalId ?? 'market'} ctx={ctx} full />
    </section>
  )
}
