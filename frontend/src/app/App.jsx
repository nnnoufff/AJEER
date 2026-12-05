// Member 4 — shell and routes. Each member adds pages only inside their own folder.
// Two portals: renter (search, book, pickup, return, report) and office (dashboard, fleet, bookings, review).
// /reference/* are Member 4's design references until the owners' real pages replace them.
import { useEffect } from 'react'
import { Route, Routes, useLocation } from 'react-router-dom'
import { Footer, Nav } from '../ui/index.js'
import { ROUTES } from './routes.js'

import Home from './Home.jsx'
import Login from './Login.jsx'
import Signup from './Signup.jsx'
import Checkout from './renter/Checkout.jsx'
import MyBookings from './renter/MyBookings.jsx'
import Dashboard from './office/Dashboard.jsx'
import Fleet from './office/Fleet.jsx'
import Bookings from './office/Bookings.jsx'
import DamageReview from './office/DamageReview.jsx'
import Cars from './reference/Cars.jsx'
import InspectionRef from './reference/Inspection.jsx'
import SettlementRef from './reference/Settlement.jsx'
import CarSearch from '../search/CarSearch.jsx'
import CarDetails from '../search/CarDetails.jsx'
import PickupCapture from '../inspection/PickupCapture.jsx'
import ReturnCompare from '../inspection/ReturnCompare.jsx'
import PolicyUpload from '../policy/PolicyUpload.jsx'
import PolicyView from '../policy/PolicyView.jsx'
import Settlement from '../settlement/Settlement.jsx'
import AskAjeer from '../chat/AskAjeer.jsx'

const NAV = [
  { to: ROUTES.refCars, label: 'السيارات' },
  { to: ROUTES.refInspection, label: 'الفحص' },
  { to: ROUTES.refReport, label: 'تقرير الإرجاع' },
  { to: ROUTES.ask, label: 'اسأل أجير' },
]

const FOOTER = [
  { title: 'العميل', links: [
    { to: ROUTES.refCars, label: 'السيارات' },
    { to: ROUTES.ask, label: 'اسأل أجير' },
    { to: ROUTES.askRental(), label: 'اسأل عن عقدك' },
    { to: ROUTES.signup, label: 'إنشاء حساب' },
  ] },
  { title: 'مكاتب التأجير', links: [
    { to: ROUTES.login, label: 'دخول المكاتب' },
    { to: ROUTES.refInspection, label: 'الفحص' },
    { to: ROUTES.refReport, label: 'تقرير الإرجاع' },
  ] },
  // Dev only: the members' pages while they are being built.
  { title: 'صفحات الفريق', links: [
    { to: ROUTES.search, label: 'البحث (حسن)' },
    { to: ROUTES.car(), label: 'تفاصيل السيارة (حسن)' },
    { to: ROUTES.checkout(), label: 'الدفع (نوف)' },
    { to: ROUTES.myBookings, label: 'حجوزاتي (نوف)' },
    { to: ROUTES.office, label: 'داشبورد المكتب (نوف)' },
    { to: ROUTES.officeFleet, label: 'الأسطول (نوف)' },
    { to: ROUTES.officeBookings, label: 'الحجوزات (نوف)' },
    { to: ROUTES.officeReview(), label: 'مراجعة الأضرار (نوف)' },
    { to: ROUTES.pickup(), label: 'الاستلام (سليمان)' },
    { to: ROUTES.return(), label: 'الإرجاع (سليمان)' },
    { to: ROUTES.report(), label: 'تقرير الإرجاع (حسن)' },
    { to: ROUTES.policyUpload, label: 'رفع الوثيقة (رغد)' },
    { to: ROUTES.policy(), label: 'الوثيقة (رغد)' },
  ] },
]

const LEGAL = 'المكاتب والأرقام والبنود أمثلة. نموذج السيارة وعلامة لكزز ملك لتويوتا، ومستخدمة للعرض فقط. أجير غير تابع للكزز.'

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <>
      <Nav links={NAV} cta={{ to: ROUTES.search, label: 'احجز سيارة' }} secondary={{ to: ROUTES.login, label: 'لمكاتب التأجير' }} />
      <main key={pathname} className="aj-main">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path={ROUTES.ask} element={<AskAjeer />} />
          <Route path="/chat/:rentalId" element={<AskAjeer />} />
          <Route path={ROUTES.login} element={<Login />} />
          <Route path={ROUTES.signup} element={<Signup />} />
          <Route path={ROUTES.search} element={<CarSearch />} />
          <Route path="/cars/:carId" element={<CarDetails />} />
          <Route path="/checkout/:carId" element={<Checkout />} />
          <Route path={ROUTES.myBookings} element={<MyBookings />} />
          <Route path={ROUTES.office} element={<Dashboard />} />
          <Route path={ROUTES.officeFleet} element={<Fleet />} />
          <Route path={ROUTES.officeBookings} element={<Bookings />} />
          <Route path="/office/review/:rentalId" element={<DamageReview />} />
          <Route path="/pickup/:rentalId" element={<PickupCapture />} />
          <Route path="/return/:rentalId" element={<ReturnCompare />} />
          <Route path="/report/:rentalId" element={<Settlement />} />
          <Route path={ROUTES.policyUpload} element={<PolicyUpload />} />
          <Route path="/policy/:companyId" element={<PolicyView />} />
          <Route path={ROUTES.refCars} element={<Cars />} />
          <Route path={ROUTES.refInspection} element={<InspectionRef />} />
          <Route path={ROUTES.refReport} element={<SettlementRef />} />
        </Routes>
      </main>
      <Footer note="سيارات من أكثر من مكتب تأجير، بفحص موثّق بالكاميرا وتقرير إرجاع واضح." columns={FOOTER} legal={LEGAL} />
    </>
  )
}
