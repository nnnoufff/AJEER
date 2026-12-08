import { CATALOG } from './catalog.js'

// Member 4 — demo data for the office visits. Runs in the browser only (no backend).
// Offices are fictional. Numbers and clauses are examples. Dates are relative to today so "today" always has work.
import { config } from '../api/config.js'

// A car without a photo: a neutral placeholder, never a photo of another car.
const NO_PHOTO = `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 100"><rect width="160" height="100" fill="#f1ece4"/><path d="M48 62h64M54 62l6-14h40l6 14M52 62v8M108 62v8" stroke="#a89c8c" stroke-width="4" fill="none" stroke-linecap="round"/><circle cx="62" cy="70" r="5" fill="#a89c8c"/><circle cx="98" cy="70" r="5" fill="#a89c8c"/></svg>')}`
// A bundled photo (/..., data:, http), a photo the office uploaded to the gateway (/data/photos/cars/...), or an Unsplash id.
export const img = (id, w = 1200) => {
  if (!id) return NO_PHOTO
  if (id.startsWith('/data/')) return `${config.gateway}${id}`
  if (/^(\/|data:|https?:)/.test(id)) return id
  return `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=70`
}

// Car photos of the real offices: src/assets/cars/<office id>/<car id>/main.jpg is the photo the site shows, the other files
// (02.jpg, 03.jpg ...) are the car's gallery. jpg, png, webp. No folder = no photo (the cards show an icon).
const PHOTO_FILES = import.meta.glob('../assets/cars/**/*.{jpg,jpeg,png,webp,avif}', { eager: true, import: 'default' })
const carPhotos = (office, id) => {
  const hits = Object.keys(PHOTO_FILES).filter((k) => k.includes(`/${office}/${id}/`)).sort()
  const main = hits.find((k) => /\/main\.\w+$/i.test(k)) ?? hits[0]
  return { photo: main ? PHOTO_FILES[main] : null, gallery: hits.filter((k) => k !== main).map((k) => PHOTO_FILES[k]) }
}

export const PHOTOS = {
  lcBlack: 'photo-1650530579355-7ad9d4766043',
  lcWhite: 'photo-1654688554491-69d21d38fb91',
  crossover: 'photo-1684849311625-b66671fb66d5',
  lcSilver: 'photo-1672859111915-302ee40a80d0',
  compact: 'photo-1642345810417-eecf7dda339b',
  classic: 'photo-1610064094665-57e727e29f8b',
}

const clause = (ref, text) => ({ ref, text })

// Terms of the example offices, reused as templates until each real office uploads its own policy.
const TEMPLATES = [
  {
    id: 'CO-01', name: 'مكتب الريم', city: 'الرياض', area: 'العليا', rating: 4.8, trips: 1240,
    terms: {
      insurance: 'comprehensive', deductible: 2000, lateFeeHour: 30, fuelFeeEighth: 20, kmPerDay: 300, extraKm: 0.5, minAge: 21,
      clauses: {
        damage: clause('البند ٤.٢', 'في التأمين الشامل يتحمّل المستأجر عن كل ضرر جديد الأقل بين تكلفة الإصلاح ونسبة التحمّل (2,000 ريال).'),
        late: clause('البند ٢.٥', 'التأخير يُحسب 30 ريال عن كل ساعة، وبحد أقصى سعر يوم.'),
        fuel: clause('البند ٦.١', 'تُسلَّم السيارة بخزان ممتلئ، وكل ثُمن ناقص 20 ريال.'),
        km: clause('البند ٦.٢', '300 كم لكل يوم، وكل كيلو زيادة نصف ريال.'),
        extend: clause('البند ٢.٣', 'يُطلب التمديد قبل موعد الإرجاع بـ 24 ساعة، ويُحسب بالسعر اليومي.'),
        cancel: clause('البند ٧.١', 'الإلغاء مجاني قبل 24 ساعة من الاستلام.'),
        drivers: clause('البند ٣.٤', 'يقود السيارة المستأجر المسجّل فقط. السائق غير المسجّل مخالفة للعقد.'),
      },
    },
  },
  {
    id: 'CO-02', name: 'مكتب الواحة', city: 'الرياض', area: 'الملقا', rating: 4.6, trips: 860,
    terms: {
      insurance: 'comprehensive', deductible: 1500, lateFeeHour: 25, fuelFeeEighth: 20, kmPerDay: 250, extraKm: 0.6, minAge: 23,
      clauses: {
        damage: clause('البند ٣.٤', 'في التأمين الشامل يتحمّل المستأجر عن كل ضرر جديد الأقل بين تكلفة الإصلاح ونسبة التحمّل (1,500 ريال).'),
        late: clause('البند ٢.٢', 'التأخير يُحسب 25 ريال عن كل ساعة، وبحد أقصى سعر يوم.'),
        fuel: clause('البند ٥.١', 'كل ثُمن ناقص من الخزان 20 ريال.'),
        km: clause('البند ٥.٢', '250 كم لكل يوم، وكل كيلو زيادة 0.6 ريال.'),
        extend: clause('البند ٢.١', 'التمديد حسب التوفر وبالسعر اليومي.'),
        cancel: clause('البند ٦.٣', 'الإلغاء مجاني قبل 48 ساعة من الاستلام.'),
        drivers: clause('البند ٣.١', 'سائق إضافي واحد مسموح إذا سُجّل في العقد.'),
      },
    },
  },
  {
    id: 'CO-03', name: 'مكتب السحاب', city: 'الرياض', area: 'النرجس', rating: 4.4, trips: 530,
    terms: {
      insurance: 'third_party', deductible: null, lateFeeHour: 30, fuelFeeEighth: 15, kmPerDay: 300, extraKm: 0.5, minAge: 21,
      clauses: {
        damage: clause('البند ٥.١', 'التأمين ضد الغير فقط: يتحمّل المستأجر كامل تكلفة إصلاح أي ضرر جديد في السيارة.'),
        late: clause('البند ٢.٤', 'التأخير يُحسب 30 ريال عن كل ساعة، وبحد أقصى سعر يوم.'),
        fuel: clause('البند ٦.٣', 'كل ثُمن ناقص من الخزان 15 ريال.'),
        km: clause('البند ٦.٤', '300 كم لكل يوم، وكل كيلو زيادة نصف ريال.'),
        extend: clause('البند ٢.٦', 'التمديد بالسعر اليومي.'),
        cancel: clause('البند ٧.٢', 'الإلغاء مجاني قبل 24 ساعة من الاستلام.'),
        drivers: clause('البند ٣.٢', 'يقود السيارة المستأجر المسجّل فقط.'),
      },
    },
  },
]

export const OFFICES = CATALOG.map((c, i) => ({
  id: c.id, name: c.name, city: 'الرياض', area: '', rating: null, trips: null, terms: TEMPLATES[i % TEMPLATES.length].terms,
}))

export const CATEGORIES = [
  { id: 'suv', label: 'دفع رباعي' },
  { id: 'family', label: 'عائلية' },
  { id: 'sedan', label: 'سيدان' },
]

// Car status of the demo bookings below (CAR-07 is out on a rental, CAR-03 is waiting for the office to review its return).
const STATUS = { 'CAR-07': 'rented', 'CAR-03': 'awaiting_review' }

export const CARS = CATALOG.flatMap((o) => o.cars.map((c) => ({
  id: c.id, office: o.id, name: c.name, year: c.year, cat: c.cat, seats: c.seats, price: c.price,
  plate: 'غير محدد', ...carPhotos(o.id, c.id), status: STATUS[c.id] ?? 'available', km: 20000,
})))

export const VIEWS = [
  { id: 'front', label: 'الأمام' },
  { id: 'front_right', label: 'الأمام يمين' },
  { id: 'right', label: 'اليمين' },
  { id: 'rear_right', label: 'الخلف يمين' },
  { id: 'rear', label: 'الخلف' },
  { id: 'rear_left', label: 'الخلف يسار' },
  { id: 'left', label: 'اليسار' },
  { id: 'front_left', label: 'الأمام يسار' },
]

export const RENTER = { id: 'U-002', name: 'عبدالله', phone: '0551234567' }
export const OFFICE_USER = { id: 'U-101', name: 'خالد', office: 'CO-01' }

// Damages found by the camera (Sulaiman's model) — blueprint coordinates in the 800x540 CarOutline.
const DMG = {
  dent: { id: 'd1', view: 'rear_left', part: 'الباب الخلفي الأيسر', type: 'صدمة', severity: 'متوسطة', conf: 0.87, x: 498, y: 360, photo: { x: 62, y: 58 } },
  oldScratch: { id: 'd2', view: 'front_right', part: 'الصدام الأمامي يمين', type: 'خدش', severity: 'بسيط', conf: 0.91, x: 140, y: 196, photo: { x: 30, y: 62 } },
  lowConf: { id: 'd3', view: 'rear', part: 'الصدام الخلفي', type: 'خدش', severity: 'بسيط', conf: 0.52, x: 712, y: 300, photo: { x: 78, y: 66 } },
  scratch: { id: 'd4', view: 'right', part: 'الباب الأمامي يمين', type: 'خدش', severity: 'متوسط', conf: 0.9, x: 380, y: 196, photo: { x: 48, y: 55 } },
}

const day = 864e5
const at = (days, hour = 10, min = 0) => {
  const d = new Date()
  d.setHours(hour, min, 0, 0)
  return new Date(d.getTime() + days * day).toISOString()
}

// status: requested | rejected | contracted | active | returned | closed
export function seedBookings() {
  return [
    // Office CO-01 — the dashboard
    { id: 'R-0433', car: 'CAR-01', renter: 'فهد', renterId: 'U-003', phone: '0559876543', start: at(5), end: at(8), status: 'requested', paid: true, created: at(0, 8, 12) },
    { id: 'R-0434', car: 'CAR-04', renter: 'ريم', renterId: 'U-004', phone: '0501112233', start: at(2), end: at(4), status: 'requested', paid: true, created: at(0, 9, 3) },
    { id: 'R-0435', car: 'CAR-09', renter: 'خالد', renterId: 'U-005', phone: '0506667788', start: at(3), end: at(5), status: 'requested', paid: true, created: at(0, 10, 40) },
    { id: 'R-0431', car: 'CAR-04', renter: 'سارة', phone: '0504445566', start: at(0, 12), end: at(1, 12), status: 'contracted', paid: true, tajeer: 'TJ-MOCK-000431' },
    { id: 'R-0412', car: 'CAR-07', renter: 'عبدالله', renterId: 'U-002', phone: '0551234567', start: at(-3, 10, 30), end: at(0, 18), status: 'active', paid: true, tajeer: 'TJ-MOCK-000412',
      pickup: { km: 9100, fuel: 8, damages: [DMG.oldScratch] } },
    { id: 'R-0405', car: 'CAR-03', renter: 'نورة', phone: '0507778899', start: at(-4), end: at(-1), status: 'returned', paid: true, tajeer: 'TJ-MOCK-000405',
      pickup: { km: 40300, fuel: 8, damages: [DMG.oldScratch] },
      ret: { km: 41200, fuel: 6, receivedAt: at(-1, 15) },
      report: { status: 'awaiting_office_review', damages: [
        { ...DMG.dent, state: 'new' }, { ...DMG.oldScratch, state: 'pre_existing' }, { ...DMG.lowConf, state: 'needs_confirmation' },
      ] } },
    { id: 'R-0390', car: 'CAR-01', renter: 'ماجد', phone: '0503216549', start: at(-12), end: at(-9), status: 'closed', paid: true, tajeer: 'TJ-MOCK-000390', total: 22500 },
    // Renter عبدالله at other offices
    { id: 'R-0377', car: 'CAR-34', renter: 'عبدالله', renterId: 'U-002', phone: '0551234567', start: at(-9), end: at(-6, 18), status: 'returned', paid: true, tajeer: 'TJ-MOCK-000377',
      pickup: { km: 15000, fuel: 8, damages: [] },
      ret: { km: 15710, fuel: 7, receivedAt: at(-6, 21) },
      report: { status: 'awaiting_renter', damages: [{ ...DMG.scratch, state: 'confirmed', cost: 900 }, { ...DMG.lowConf, state: 'rejected' }] } },
    { id: 'R-0301', car: 'CAR-35', renter: 'عبدالله', renterId: 'U-002', phone: '0551234567', start: at(-40), end: at(-37), status: 'closed', paid: true, tajeer: 'TJ-MOCK-000301', total: 7800 },
  ]
}

export { DMG }
