// Member 4 — home page: hero with the 3D car and search, one row per part of the journey, renter/office split, CTA.
import { Suspense, lazy, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CarOutline, Icon, useReveal } from '../ui/index.js'
import { CARS, img } from './reference/data.js'
import { ROUTES } from './routes.js'
import './home.css'

const CarModel = lazy(() => import('../ui/CarModel.jsx')) // keeps three.js out of the main bundle

const PHRASES = ['وسلّمها بدون خلاف.', 'بصور مقفلة بوقتها.', 'واعرف وش عليك قبل.']

// Types and deletes each phrase in turn, like a cursor writing.
function useTyping(list, speed = 55, hold = 1800) {
  const [i, setI] = useState(0)
  const [n, setN] = useState(0)
  const [del, setDel] = useState(false)
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setN(list[i].length)
      return
    }
    let t
    if (!del && n < list[i].length) t = setTimeout(() => setN(n + 1), speed)
    else if (!del) t = setTimeout(() => setDel(true), hold)
    else if (n > 0) t = setTimeout(() => setN(n - 1), speed / 2)
    else {
      setDel(false)
      setI((i + 1) % list.length)
    }
    return () => clearTimeout(t)
  }, [n, del, i, list, speed, hold])
  return list[i].slice(0, n)
}

function Search() {
  const go = useNavigate()
  return (
    <form className="aj-search" data-reveal onSubmit={(e) => { e.preventDefault(); go(ROUTES.refCars) }}>
      <label><span>المدينة</span>
        <select defaultValue="riyadh"><option value="riyadh">الرياض</option><option value="jeddah">جدة</option><option value="dammam">الدمام</option></select>
      </label>
      <label><span>الاستلام</span><input type="date" defaultValue="2026-12-12" /></label>
      <label><span>التسليم</span><input type="date" defaultValue="2026-12-15" /></label>
      <button type="submit" className="aj-btn aj-btn-ink">ابحث</button>
    </form>
  )
}

function Row({ title, text, to, cta, children, flip }) {
  return (
    <section className={`aj-row aj-wrap ${flip ? 'flip' : ''}`}>
      <div className="aj-row-text" data-reveal>
        <h2 className="aj-h2">{title}</h2>
        <p className="aj-muted">{text}</p>
        <Link to={to} className="aj-btn aj-btn-ghost">{cta}</Link>
      </div>
      <div className="aj-row-media" data-reveal>{children}</div>
    </section>
  )
}

export default function Home() {
  const typed = useTyping(PHRASES)
  useReveal()

  return (
    <>
      <section className="aj-hero aj-wrap">
        <div>
          <h1 className="aj-display">
            استأجر سيارتك بثقة،
            <br />
            <span className="aj-typed">{typed}<i className="aj-caret" aria-hidden="true" /></span>
          </h1>
          <p className="aj-lead" data-reveal>قارن سيارات أكثر من مكتب تأجير في مدينتك. الفحص بالكاميرا، وتقرير الإرجاع واضح، وكل رقم معه البند حقه.</p>
        </div>
        <div className="aj-stage" data-reveal>
          <Suspense fallback={null}>
            <CarModel className="aj-stage-canvas" />
          </Suspense>
          <p className="aj-stage-hint">
            <span className="aj-hint-mouse">اسحب بالماوس عشان تلف السيارة</span>
            <span className="aj-hint-touch">اسحب يمين ويسار عشان تلف السيارة</span>
          </p>
        </div>
        <Search />
      </section>

      <div className="aj-rows">
        <Row title="سيارات من أكثر من مكتب" text="قارن السعر ونوع التأمين ونسبة التحمّل بين المكاتب. قل ميزانيتك، وإذا ما فيه شي فيها نعرض لك أقرب البدائل." to={ROUTES.refCars} cta="تصفح السيارات">
          <div className="aj-stack">
            {[CARS[5], CARS[3], CARS[0]].map((c, n) => <img key={c.id} src={img(c.photo, 700)} alt="" style={{ '--n': n }} />)}
          </div>
        </Row>

        <Row flip title="فحص ما يقبل الجدال" text="صوّر وامشِ: ثمان صور عند الاستلام وثمان عند الإرجاع بنفس الزوايا. كل صورة تنقفل بوقتها وموقعها، والنظام يفرّق الضرر الجديد عن القديم، والمكتب يراجع." to={ROUTES.refInspection} cta="شوف الفحص">
          <div className="aj-glow">
            <svg viewBox="0 0 800 540" className="aj-mini-bp" aria-hidden="true">
              <CarOutline />
              <circle cx="498" cy="360" r="22" className="bp-pulse" />
              <circle cx="498" cy="360" r="10" className="bp-dmg-dot new" />
              <circle cx="118" cy="196" r="9" className="bp-dmg-dot" />
            </svg>
          </div>
        </Row>

        <Row title="تقرير إرجاع تفهمه" text="كل مبلغ معه سببه: الضرر من صور الفحص، وتكلفة الإصلاح من فاتورة المكتب، والحد الأقصى من عقدك. ما نخمّن أسعار." to={ROUTES.refReport} cta="شوف التقرير">
          <div className="aj-glow">
            <div className="aj-mini-card">
              <p className="aj-muted">أقصى ما تتحمّله</p>
              <p className="aj-mini-amount">2,000 <small>ريال</small></p>
              <div className="aj-mini-line"><span>نوع التأمين</span><span>شامل</span></div>
              <div className="aj-mini-line"><span>الضرر الجديد</span><span>خدش متوسط</span></div>
            </div>
          </div>
        </Row>

        <Row flip title="اسأل بصوتك أو بالكتابة" text="قل: أبي سيارة عائلية بـ 300 باليوم من بكرة. أجير يدوّر لك في كل المكاتب، ويجاوب عن التأمين والتمديد من عقدك مع رقم البند." to={ROUTES.ask} cta="اسأل أجير">
          <div className="aj-glow">
            <div className="aj-mini-chat">
              <p className="me">أبي سيارة بحدود 200 باليوم من 12 لين 15</p>
              <p className="bot">لقيت لك 3. أرخصها 120 ريال باليوم من مكتب السحاب.<span>بحث في 3 مكاتب</span></p>
            </div>
          </div>
        </Row>
      </div>

      <section className="aj-split aj-wrap">
        <div data-reveal>
          <p className="aj-eyebrow">للمستأجر</p>
          <h2 className="aj-h2">احجز، استلم، وسلّم<br />بدون مفاجآت</h2>
          <Link to={ROUTES.refCars} className="aj-link">ابدأ الحجز {Icon.arrow}</Link>
        </div>
        <div data-reveal>
          <p className="aj-eyebrow">لمكاتب التأجير</p>
          <h2 className="aj-h2">فحص بالكاميرا، ونزاعات<br />أقل مع العملاء</h2>
          <Link to={ROUTES.refInspection} className="aj-link">كيف يشتغل الفحص {Icon.arrow}</Link>
        </div>
      </section>

      <section className="aj-wrap">
        <div className="aj-cta" data-reveal>
          <h2 className="aj-h2">رحلتك الجاية تبدأ من هنا</h2>
          <div className="aj-cta-btns">
            <Link to={ROUTES.refCars} className="aj-btn aj-btn-light">احجز سيارة</Link>
            <Link to={ROUTES.ask} className="aj-btn aj-btn-outline-light">اسأل أجير</Link>
          </div>
        </div>
      </section>
    </>
  )
}
