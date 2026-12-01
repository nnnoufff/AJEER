// Member 4 — shell and routes. Each member adds pages only inside their own folder.
import { Link, Navigate, Route, Routes } from 'react-router-dom'

import Login from './Login.jsx'
import PickupCapture from '../inspection/PickupCapture.jsx'
import ReturnCompare from '../inspection/ReturnCompare.jsx'
import PolicyUpload from '../policy/PolicyUpload.jsx'
import PolicyView from '../policy/PolicyView.jsx'
import Settlement from '../settlement/Settlement.jsx'
import AskAjeer from '../chat/AskAjeer.jsx'

const DEMO = 'R-2026-0412'

export default function App() {
  return (
    <div>
      <nav style={{ display: 'flex', gap: 12, padding: 12, flexWrap: 'wrap' }}>
        <Link to="/login">Login</Link>
        <Link to={`/pickup/${DEMO}`}>Pickup</Link>
        <Link to={`/return/${DEMO}`}>Return</Link>
        <Link to={`/settlement/${DEMO}`}>Settlement</Link>
        <Link to={`/chat/${DEMO}`}>Ask AJEER</Link>
        <Link to="/policy/upload">Policy upload</Link>
        <Link to="/policy/OFF-07">Policy</Link>
      </nav>
      <Routes>
        <Route path="/" element={<Navigate to="/login" />} />
        <Route path="/login" element={<Login />} />
        <Route path="/pickup/:rentalId" element={<PickupCapture />} />
        <Route path="/return/:rentalId" element={<ReturnCompare />} />
        <Route path="/settlement/:rentalId" element={<Settlement />} />
        <Route path="/chat/:rentalId" element={<AskAjeer />} />
        <Route path="/policy/upload" element={<PolicyUpload />} />
        <Route path="/policy/:officeId" element={<PolicyView />} />
      </Routes>
    </div>
  )
}
