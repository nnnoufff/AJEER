// Member 4 — sample data for the reference designs and the home page. Numbers and clauses are examples only.
// Sample offices CO-01..CO-03 (contracts/fixtures/gateway/companies.json). Demo office CO-01: comprehensive,
// deductible 2,000 SAR, daily rate 180 SAR. Office names are fictional.
// Car photos are hot-linked from Unsplash (free licence) until they are saved in frontend/public/cars/.
export const img = (id, w = 1200) => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=70`

export const CARS = [
  { id: 1, name: 'تويوتا لاندكروزر', year: 2023, cls: 'suv', seats: 8, office: 'مكتب الريم', ins: 'تأمين شامل', price: 520, photo: 'photo-1650530579355-7ad9d4766043' },
  { id: 2, name: 'تويوتا لاندكروزر', year: 2022, cls: 'suv', seats: 8, office: 'مكتب الواحة', ins: 'تأمين شامل', price: 480, photo: 'photo-1654688554491-69d21d38fb91' },
  { id: 3, name: 'SUV عائلية', year: 2023, cls: 'family', seats: 7, office: 'مكتب الواحة', ins: 'تأمين شامل', price: 340, photo: 'photo-1684849311625-b66671fb66d5' },
  { id: 4, name: 'تويوتا لاندكروزر', year: 2019, cls: 'suv', seats: 7, office: 'مكتب السحاب', ins: 'ضد الغير', price: 390, photo: 'photo-1672859111915-302ee40a80d0' },
  { id: 5, name: 'SUV عائلية', year: 2021, cls: 'family', seats: 5, office: 'مكتب الريم', ins: 'تأمين شامل', price: 290, photo: 'photo-1642345810417-eecf7dda339b' },
  { id: 6, name: 'SUV بيضاء', year: 2022, cls: 'family', seats: 5, office: 'مكتب السحاب', ins: 'ضد الغير', price: 310, photo: 'photo-1610064094665-57e727e29f8b' },
]
export const FILTERS = [
  { id: 'all', label: 'الكل' },
  { id: 'suv', label: 'دفع رباعي' },
  { id: 'family', label: 'عائلية' },
  { id: 'sedan', label: 'سيدان' },
]

// status follows contracts DamageStatus: new | pre_existing | needs_confirmation (never charged until staff confirm).
export const DAMAGES = [
  { id: 'd1', view: 'left', part: 'الباب الخلفي الأيسر', type: 'خدش', severity: 'متوسط', conf: 91, isNew: true, status: 'new', x: 498, y: 360 },
  { id: 'd2', view: 'front_right', part: 'الصدام الأمامي — يمين', type: 'صدمة', severity: 'بسيط', conf: 88, isNew: false, status: 'pre_existing', x: 118, y: 196 },
  { id: 'd3', view: 'rear', part: 'الصدام الخلفي', type: 'خدش', severity: 'بسيط', conf: 84, isNew: false, status: 'pre_existing', x: 712, y: 262 },
  { id: 'd4', view: 'rear', part: 'الصدام الخلفي — يسار', type: 'خدش', severity: 'بسيط', conf: 58, isNew: true, status: 'needs_confirmation', x: 700, y: 318 },
]

// Return report in status awaiting_renter (contracts ReportStatus): the office reviewed and approved it.
// AJEER never estimates a repair cost: the office entered it from its invoice; the contract caps the renter's share.
export const SETTLE_ITEMS = [
  { label: 'نوع التأمين', value: 'شامل — نسبة التحمّل 2,000 ريال', clause: 'البند ٤.٢ — في التأمين الشامل يتحمّل المستأجر عن كل ضرر جديد الأقل بين تكلفة الإصلاح ونسبة التحمّل.' },
  { label: 'خدش جديد — الباب الخلفي الأيسر', value: '2,000 ريال', clause: 'ظهر في صور الإرجاع وما كان في صور الاستلام (ثقة 91٪). تكلفة الإصلاح من فاتورة المكتب 3,500 ريال، وتدفع الحد الأقصى في عقدك فقط.' },
  { label: 'صدمة — الصدام الأمامي يمين', value: '0 ريال', clause: 'موجودة في صور الاستلام، فما تنحسب عليك.' },
  { label: 'خدش منخفض الثقة — الصدام الخلفي', value: 'مرفوض — 0 ريال', clause: 'ثقة 58٪. راجعه موظف المكتب ورفضه، فما ينحسب عليك.' },
  { label: 'تأخير 5 ساعات', value: '150 ريال', clause: 'البند ٢.٥ — 30 ريال عن كل ساعة تأخير من موعد الإرجاع لين استلام المكتب.' },
  { label: 'الوقود ناقص ثُمنين', value: '40 ريال', clause: 'البند ٦.١ — كل ثُمن ناقص من الخزان 20 ريال.' },
]
export const RENTER_AMOUNT = 2190
export const STEPS = [
  { label: 'صور الإرجاع', state: 'done' },
  { label: 'استلام المكتب', state: 'done' },
  { label: 'مراجعة المكتب', state: 'done' },
  { label: 'موافقتك والدفع', state: 'now' },
]
