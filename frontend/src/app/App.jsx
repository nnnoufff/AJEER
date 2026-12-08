// Member 4 — shell and routes. Two portals: renter (search, book, pickup, return, report) and office
// (dashboard, bookings, fleet, review, terms). Ask AJEER floats on every page of both.
// Demo build: every page reads and writes the demo store (src/demo/), no backend calls.
import { useEffect, useRef } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { Footer, Icon, Nav } from '../ui/index.js'
import { useDemo } from '../demo/store.jsx'
import { ROUTES } from './routes.js'
import { config } from '../api/config.js'
import { MODEL_CREDIT } from '../ui/modelCredit.js'

import Home from './Home.jsx'
import Login from './Login.jsx'
import Signup from './Signup.jsx'
import Checkout from './renter/Checkout.jsx'
import MyBookings from './renter/MyBookings.jsx'
import OfficeLayout from './office/OfficeLayout.jsx'
import Dashboard from './office/Dashboard.jsx'
import Fleet from './office/Fleet.jsx'
import Maintenance from './office/Maintenance.jsx'
import Bookings from './office/Bookings.jsx'
import DamageReview from './office/DamageReview.jsx'
import CarSearch from '../search/CarSearch.jsx'
import CarDetails from '../search/CarDetails.jsx'
import PickupCapture from '../inspection/PickupCapture.jsx'
import ReturnCompare from '../inspection/ReturnCompare.jsx'
import PolicyUpload from '../policy/PolicyUpload.jsx'
import PolicyView from '../policy/PolicyView.jsx'
import Settlement from '../settlement/Settlement.jsx'
import AskAjeer from '../chat/AskAjeer.jsx'
import AgentDock from '../chat/AgentDock.jsx'

const FOOTER = [
  { title: 'العميل', links: [
    { to: ROUTES.search, label: 'السيارات' },
    { to: ROUTES.myBookings, label: 'حجوزاتي' },
    { to: ROUTES.ask, label: 'اسأل أجير' },
    { to: ROUTES.signup, label: 'إنشاء حساب' },
  ] },
  { title: 'مكاتب التأجير', links: [
    { to: ROUTES.officeLogin, label: 'دخول المكاتب' },
    { to: ROUTES.signup, label: 'سجّل مكتبك' },
    ...(config.demo ? [{ to: ROUTES.policy(), label: 'مثال: شروط مكتب' }] : []),
  ] },
  // the demo store only: the real system has no example data to reset
  ...(config.demo ? [{ title: 'العرض', links: [{ to: ROUTES.reset, label: 'إعادة ضبط البيانات' }] }] : []),
]

const CREDIT = config.car3d && (
  <>
    مجسم السيارة ثلاثي الأبعاد من <a href={MODEL_CREDIT.url} target="_blank" rel="noreferrer">{MODEL_CREDIT.name}</a>
    {' '}· لكزس وتويوتا علامات تجارية لمالكها، وأجير غير مرتبط بها.
  </>
)
const LEGAL = `${config.demo ? 'المكاتب والأرقام والبنود أمثلة. ' : ''}الدفع وعقد تأجير تجريبيان. أسماء السيارات وعلاماتها التجارية لمالكيها، وأجير غير مرتبط بها.`

function RenterLayout() {
  const { session } = useDemo()
  const { pathname } = useLocation()
  const renter = session?.role === 'renter'
  return (
    <>
      <Nav
        links={[
          { to: '/', label: 'الرئيسية', end: true },
          { to: ROUTES.search, label: 'استئجار سيارة' },
          ...(renter ? [{ to: ROUTES.myBookings, label: 'حجوزاتي' }] : []),
          // One login for everyone, so no separate "office" entry: an office user, once signed in, gets their dashboard link.
          ...(session?.role === 'office' ? [{ to: ROUTES.office, label: 'لوحة المكتب', plain: true }] : []),
          { to: '/#how', label: 'كيف يعمل؟', plain: true },
        ]}
        cta={renter ? { to: ROUTES.myBookings, label: session.name, icon: Icon.user } : { to: ROUTES.login, label: 'تسجيل الدخول', icon: Icon.user }}
      />
      <main key={pathname} className="aj-main"><Outlet /></main>
      <Footer note="سيارات من أكثر من مكتب تأجير، بفحص موثّق بالكاميرا وتقرير إرجاع واضح." columns={FOOTER} legal={LEGAL} credit={CREDIT} />
      <AgentDock />
    </>
  )
}

function Reset() {
  const { reset, toast } = useDemo()
  const done = useRef(false)
  useEffect(() => {
    if (done.current) return
    done.current = true
    reset()
    toast('رجعت البيانات للبداية')
  }, [reset, toast])
  return <Navigate to="/" replace />
}

export default function App() {
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  return (
    <Routes>
      <Route element={<RenterLayout />}>
        <Route path="/" element={<Home />} />
        <Route path={ROUTES.ask} element={<AskAjeer />} />
        <Route path="/chat/:rentalId" element={<AskAjeer />} />
        <Route path={ROUTES.login} element={<Login />} />
        <Route path={ROUTES.signup} element={<Signup />} />
        <Route path={ROUTES.search} element={<CarSearch />} />
        <Route path="/cars/:carId" element={<CarDetails />} />
        <Route path="/checkout/:carId" element={<Checkout />} />
        <Route path={ROUTES.myBookings} element={<MyBookings />} />
        <Route path="/pickup/:rentalId" element={<PickupCapture />} />
        <Route path="/return/:rentalId" element={<ReturnCompare />} />
        <Route path="/report/:rentalId" element={<Settlement />} />
        <Route path="/policy/:companyId" element={<PolicyView />} />
        <Route path={ROUTES.reset} element={<Reset />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
      <Route path="/office" element={<OfficeLayout dock={<AgentDock />} />}>
        <Route index element={<Dashboard />} />
        <Route path="bookings" element={<Bookings />} />
        <Route path="fleet" element={<Fleet />} />
        <Route path="maintenance" element={<Maintenance />} />
        <Route path="review/:rentalId" element={<DamageReview />} />
        <Route path="policy" element={<PolicyUpload />} />
      </Route>
    </Routes>
  )
}
