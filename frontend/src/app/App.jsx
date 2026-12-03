// Member 4 — routes. Each member adds pages only inside their own folder.
import { Navigate, Route, Routes } from 'react-router-dom'

import Layout from './Layout.jsx'
import Login from './Login.jsx'
import Dashboard from './Dashboard.jsx'
import Bookings from './Bookings.jsx'
import { SessionProvider } from './session.jsx'
import PickupCapture from '../inspection/PickupCapture.jsx'
import ReturnCompare from '../inspection/ReturnCompare.jsx'
import PolicyUpload from '../policy/PolicyUpload.jsx'
import PolicyView from '../policy/PolicyView.jsx'
import Settlement from '../settlement/Settlement.jsx'
import AskAjeer from '../chat/AskAjeer.jsx'

export default function App() {
  return (
    <SessionProvider>
      <Routes>
        <Route path="/" element={<Navigate to="/login" />} />
        <Route path="/login" element={<Login />} />
        <Route element={<Layout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/bookings" element={<Bookings />} />
          <Route path="/pickup/:rentalId" element={<PickupCapture />} />
          <Route path="/return/:rentalId" element={<ReturnCompare />} />
          <Route path="/settlement/:rentalId" element={<Settlement />} />
          <Route path="/chat/:rentalId" element={<AskAjeer />} />
          <Route path="/policy/upload" element={<PolicyUpload />} />
          <Route path="/policy/:officeId" element={<PolicyView />} />
        </Route>
      </Routes>
    </SessionProvider>
  )
}
