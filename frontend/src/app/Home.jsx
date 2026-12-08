// Member 4 — home page: hero with the 3D car and search, one row per part of the journey, renter/office split, CTA.
import { Suspense, lazy, useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { CarOutline, Icon, useReveal } from '../ui/index.js'
import { CARS, PHOTOS, img } from '../demo/data.js'
import { config } from '../api/config.js'
import { companyCars, listCompanies } from '../api/gateway.js'
import { DEFAULT_FROM, DEFAULT_TO } from '../demo/dates.js'
import { ROUTES } from './routes.js'
import './home.css'

const CarModel = lazy(() => import('../ui/CarModel.jsx')) // keeps three.js out of the main bundle

// The 3D car's author allowed its use on the condition that he is credited under it.
const MODEL_CREDIT = { name: 'parsaBABALOO', url: 'https://github.com/parsaBABALOO/Lexus-LX700h-Cinematic-3D-Experience' }

const PHRASES = ['بصور مقفلة بوقتها!', 'وسلّمها بدون خلاف.', 'واعرف وش عليك قبل.']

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
  const [from, setFrom] = useState(DEFAULT_FROM)
  const [to, setTo] = useState(DEFAULT_TO)
  return (
    <form className="aj-search" onSubmit={(e) => { e.preventDefault(); go(`${ROUTES.search}?from=${from}&to=${to}`) }}>
      <label className="aj-sf aj-sf-city">
        <span className="aj-sf-i">{Icon.pin}</span>
        <span className="aj-sf-t"><span>المدينة</span><select defaultValue="riyadh"><option value="riyadh">الرياض</option></select></span>
        <span className="aj-sf-chev">{Icon.chevron}</span>
      </label>
      <label className="aj-sf">
        <span className="aj-sf-i">{Icon.calendar}</span>
        <span className="aj-sf-t"><span>تاريخ الاستلام</span><input type="date" value={from} min={DEFAULT_FROM()} onChange={(e) => setFrom(e.target.value)} /></span>
      </label>
      <label className="aj-sf">
        <span className="aj-sf-i">{Icon.calendar}</span>
        <span className="aj-sf-t"><span>تاريخ التسليم</span><input type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} /></span>
      </label>
      <button type="submit" className="aj-btn aj-btn-ink">{Icon.search} ابحث</button>
    </form>
  )
}

const FEATURES = [
  { icon: Icon.camera, title: 'توثيق ذكي', text: 'قبل وبعد الاستئجار' },
  { icon: Icon.shieldCheck, title: 'تأمين واضح', text: 'شروط كل مكتب قبل الحجز' },
  { icon: Icon.car, title: 'مقارنة سهلة', text: 'بين المكاتب' },
  { icon: Icon.bolt, title: 'تجربة سريعة', text: 'من الحجز إلى التسليم' },
]

// Road lines: the logo's two edges, used as decoration.
const Road = ({ className }) => (
  <svg viewBox="0 0 130 34" className={className} aria-hidden="true">
    <path d="M2 32h16L36 2h-8Z" fill="#c8894a" opacity="0.55" />
    <path d="M22 32h16L56 2h-8Z" fill="#e9b57c" opacity="0.7" />
    <path d="M58 2h70" stroke="#e9b57c" strokeWidth="1.5" />
  </svg>
)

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

// The offices' own photos: the cover of one car from each of three offices (demo mode: the demo cars).
function useOfficePhotos() {
  const [photos, setPhotos] = useState(config.demo ? [CARS[5], CARS[3], CARS[0]].map((c) => c.photo) : [])
  useEffect(() => {
    if (config.demo) return
    let live = true
    listCompanies()
      .then(({ companies }) => Promise.all(companies.map((c) => companyCars(c.company_id).catch(() => ({ cars: [] })))))
      .then((lists) => {
        const covers = lists.map(({ cars }) => cars.find((c) => c.photo_urls?.length)?.photo_urls[0]).filter(Boolean)
        if (live) setPhotos(covers.slice(0, 3))
      })
      .catch(() => {})
    return () => { live = false }
  }, [])
  return photos
}

export default function Home() {
  const typed = useTyping(PHRASES)
  const stack = useOfficePhotos()
  const { hash } = useLocation()
  useReveal()
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth' })
  }, [hash])

  return (
    <>
      <section className="aj-hero">
        <div className="aj-wrap aj-hero-in">
          <div className="aj-hero-text">
            <h1 className="aj-display">
              استأجر سيارتك بثقة،
              <br />
              <span className="aj-typed">{typed}<i className="aj-caret" aria-hidden="true" /></span>
            </h1>
            <p className="aj-lead">قارن سيارات أكثر من مكتب تأجير في مدينتك، وافحص حالتها بالذكاء الاصطناعي، ووثّق كل خطوة بكل شفافية.</p>
            <Road className="aj-hero-road" />
          </div>
          <div className="aj-hero-media">
            <span className="aj-hero-band" aria-hidden="true" />
            <div className="aj-stage">
              {config.car3d ? (
                <Suspense fallback={null}>
                  <CarModel className="aj-stage-canvas" />
                </Suspense>
              ) : (
                <img className="aj-stage-canvas aj-stage-photo" src={img(PHOTOS.lcWhite, 1200)} alt="" />
              )}
            </div>
            {config.car3d && (
              <p className="aj-credit">
                مجسم السيارة ثلاثي الأبعاد من <a href={MODEL_CREDIT.url} target="_blank" rel="noreferrer">{MODEL_CREDIT.name}</a>
                {' '}· لكزس وتويوتا علامات تجارية لمالكها، وأجير غير مرتبط بها.
              </p>
            )}
            <div className="aj-float aj-float-a"><span>{Icon.camera}</span>توثيق حالة السيارة<br />بالذكاء الاصطناعي</div>
            <div className="aj-float aj-float-b"><span>{Icon.shieldCheck}</span>كل مبلغ مع<br />بنده من العقد</div>
          </div>
          <Search />
          <ul className="aj-feats">
            {FEATURES.map((f) => (
              <li key={f.title}><span className="aj-feat-i">{f.icon}</span><div><b>{f.title}</b><span>{f.text}</span></div></li>
            ))}
          </ul>
        </div>
      </section>

      <div className="aj-rows" id="how">
        <Row title="سيارات من أكثر من مكتب" text="قارن السعر ونوع التأمين ونسبة التحمّل بين المكاتب. قل ميزانيتك، وإذا ما فيه شي فيها نعرض لك أقرب البدائل." to={ROUTES.search} cta="تصفح السيارات">
          <div className="aj-stack">
            {stack.map((p, n) => <img key={p} src={img(p, 700)} alt="" style={{ '--n': n }} />)}
          </div>
        </Row>

        <Row flip title="فحص ما يقبل الجدال" text="صوّر وامشِ: ثمان صور عند الاستلام وثمان عند الإرجاع بنفس الزوايا. كل صورة تنقفل بوقتها وموقعها، والنظام يفرّق الضرر الجديد عن القديم، والمكتب يراجع." to={ROUTES.pickup()} cta="جرّب الفحص">
          <div className="aj-glow">
            <svg viewBox="0 0 800 540" className="aj-mini-bp" aria-hidden="true">
              <CarOutline />
              <circle cx="498" cy="360" r="22" className="bp-pulse" />
              <circle cx="498" cy="360" r="10" className="bp-dmg-dot new" />
              <circle cx="118" cy="196" r="9" className="bp-dmg-dot" />
            </svg>
          </div>
        </Row>

        <Row title="تقرير إرجاع تفهمه" text="كل مبلغ معه سببه: الضرر من صور الفحص، وتكلفة الإصلاح من فاتورة المكتب، والحد الأقصى من عقدك. ما نخمّن أسعار." to={ROUTES.report()} cta="شوف التقرير">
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
              <p className="bot">لقيت لك 3 سيارات في ميزانيتك. أرخصها 160 ريال باليوم.<span>بحث في كل المكاتب</span></p>
            </div>
          </div>
        </Row>
      </div>

      <section className="aj-split aj-wrap">
        <div data-reveal>
          <p className="aj-eyebrow">للمستأجر</p>
          <h2 className="aj-h2">احجز، استلم، وسلّم<br />بدون مفاجآت</h2>
          <Link to={ROUTES.search} className="aj-link">ابدأ الحجز {Icon.arrow}</Link>
        </div>
        <div data-reveal>
          <p className="aj-eyebrow">لمكاتب التأجير</p>
          <h2 className="aj-h2">فحص بالكاميرا، ونزاعات<br />أقل مع العملاء</h2>
          <Link to={ROUTES.officeLogin} className="aj-link">جرّب لوحة المكتب {Icon.arrow}</Link>
        </div>
      </section>

      <section className="aj-wrap">
        <div className="aj-cta" data-reveal>
          <h2 className="aj-h2">رحلتك الجاية تبدأ من هنا</h2>
          <div className="aj-cta-btns">
            <Link to={ROUTES.search} className="aj-btn aj-btn-light">احجز سيارة</Link>
            <Link to={ROUTES.ask} className="aj-btn aj-btn-outline-light">اسأل أجير</Link>
          </div>
        </div>
      </section>
    </>
  )
}
