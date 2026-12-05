// Member 4 — shell and routes. Each member adds pages only inside their own folder.
// /reference/* are Member 4's design references until the owners' real pages replace them.
import { useEffect } from 'react'
import { Route, Routes, useLocation } from 'react-router-dom'
import { Footer, Nav } from '../ui/index.js'
import { COMPANY_ID, DEMO_RENTAL, ROUTES } from './routes.js'

import Home from './Home.jsx'
import Login from './Login.jsx'
import Cars from './reference/Cars.jsx'
import InspectionRef from './reference/Inspection.jsx'
import SettlementRef from './reference/Settlement.jsx'
import PickupCapture from '../inspection/PickupCapture.jsx'
import ReturnCompare from '../inspection/ReturnCompare.jsx'
import PolicyUpload from '../policy/PolicyUpload.jsx'
import PolicyView from '../policy/PolicyView.jsx'
import Settlement from '../settlement/Settlement.jsx'
import AskAjeer from '../chat/AskAjeer.jsx'

const NAV = [
  { to: ROUTES.cars, label: 'السيارات' },
  { to: ROUTES.inspection, label: 'الفحص' },
  { to: ROUTES.settlement, label: 'المخالصة' },
  { to: ROUTES.ask, label: 'اسأل أجير' },
]

const FOOTER = [
  { title: 'المستأجر', links: [
    { to: ROUTES.cars, label: 'السيارات' },
    { to: ROUTES.ask, label: 'اسأل قبل الحجز' },
    { to: ROUTES.askRental(), label: 'اسأل عن عقدك' },
  ] },
  { title: 'الموظفين', links: [
    { to: '/login', label: 'دخول الموظفين' },
    { to: ROUTES.inspection, label: 'الفحص' },
    { to: ROUTES.settlement, label: 'المخالصة' },
  ] },
  // Dev only: the members' pages while they are being built.
  { title: 'صفحات الفريق', links: [
    { to: `/pickup/${DEMO_RENTAL}`, label: 'الاستلام' },
    { to: `/return/${DEMO_RENTAL}`, label: 'التسليم' },
    { to: `/settlement/${DEMO_RENTAL}`, label: 'المخالصة' },
    { to: '/policy/upload', label: 'رفع الوثيقة' },
    { to: `/policy/${COMPANY_ID}`, label: 'الوثيقة' },
  ] },
]

const LEGAL = 'الأرقام والبنود أمثلة. نموذج السيارة وعلامة لكزز ملك لتويوتا، ومستخدمة للعرض فقط. أجير غير تابع للكزز.'

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <>
      <Nav links={NAV} cta={{ to: ROUTES.cars, label: 'احجز سيارة' }} secondary={{ to: '/login', label: 'لموظفي الفروع' }} />
      <main key={pathname} className="aj-main">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path={ROUTES.ask} element={<AskAjeer />} />
          <Route path="/chat/:rentalId" element={<AskAjeer />} />
          <Route path={ROUTES.cars} element={<Cars />} />
          <Route path={ROUTES.inspection} element={<InspectionRef />} />
          <Route path={ROUTES.settlement} element={<SettlementRef />} />
          <Route path="/login" element={<Login />} />
          <Route path="/pickup/:rentalId" element={<PickupCapture />} />
          <Route path="/return/:rentalId" element={<ReturnCompare />} />
          <Route path="/settlement/:rentalId" element={<Settlement />} />
          <Route path="/policy/upload" element={<PolicyUpload />} />
          <Route path="/policy/:companyId" element={<PolicyView />} />
        </Routes>
      </main>
      <Footer note="استئجار سيارات من فروع الشركة، بفحص موثّق ومخالصة واضحة." columns={FOOTER} legal={LEGAL} />
    </>
  )
}
