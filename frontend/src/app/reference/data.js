// Member 4 — sample data for the reference designs and the home page. Numbers and clauses are examples only.
// Sample policy (as in the system design doc): comprehensive, deductible 2,000 SAR, daily rate 180 SAR.
// Car photos are hot-linked from Unsplash (free licence) until they are saved in frontend/public/cars/.
export const img = (id, w = 1200) => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=70`

export const CARS = [
  { id: 1, name: 'تويوتا لاندكروزر', year: 2023, cls: 'suv', seats: 8, branch: 'فرع العليا', km: '2.1 كم', price: 520, photo: 'photo-1650530579355-7ad9d4766043' },
  { id: 2, name: 'تويوتا لاندكروزر', year: 2022, cls: 'suv', seats: 8, branch: 'فرع الملقا', km: '4.8 كم', price: 480, photo: 'photo-1654688554491-69d21d38fb91' },
  { id: 3, name: 'SUV عائلية', year: 2023, cls: 'family', seats: 7, branch: 'فرع النرجس', km: '6.0 كم', price: 340, photo: 'photo-1684849311625-b66671fb66d5' },
  { id: 4, name: 'تويوتا لاندكروزر', year: 2019, cls: 'suv', seats: 7, branch: 'فرع السليمانية', km: '7.3 كم', price: 390, photo: 'photo-1672859111915-302ee40a80d0' },
  { id: 5, name: 'SUV عائلية', year: 2021, cls: 'family', seats: 5, branch: 'فرع العليا', km: '2.1 كم', price: 290, photo: 'photo-1642345810417-eecf7dda339b' },
  { id: 6, name: 'SUV بيضاء', year: 2022, cls: 'family', seats: 5, branch: 'فرع الياسمين', km: '9.4 كم', price: 310, photo: 'photo-1610064094665-57e727e29f8b' },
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

export const SETTLE_ITEMS = [
  { label: 'نوع التأمين', value: 'شامل', clause: 'البند ٣.١ — السيارة مؤمنة تأميناً شاملاً طوال مدة العقد وأي تمديد له.' },
  { label: 'نسبة التحمّل', value: '2,000 ريال', clause: 'البند ٤.٢ — يتحمل المستأجر قيمة التحمّل المحددة في وثيقة التأمين إذا كان متسبباً.' },
  { label: 'الضرر الجديد', value: 'خدش متوسط — الباب الخلفي الأيسر', clause: 'تقرير المقارنة: ظهر في صور التسليم ولم يظهر في صور الاستلام (ثقة 91٪).' },
  { label: 'مبلغ تقدير', value: '450 ريال', clause: 'تقرير تقدير للضرر الجديد. أقل من نسبة التحمّل، فتدفع مبلغ الإصلاح فقط (البند ٤.٢).' },
  { label: 'خدش منخفض الثقة', value: 'مرفوض — غير محسوب', clause: 'الصدام الخلفي — ثقة 58٪. راجعه موظف الفرع ورفضه، فما ينحسب عليك.' },
]
// Claim status staff_approved (contracts ClaimStatus). No traffic accident (S06), so Najm is skipped.
// The renter can accept (-> closed) or dispute (-> disputed) only after staff approval.
export const RENTER_AMOUNT = 450
export const STEPS = [
  { label: 'الفحص', state: 'done' },
  { label: 'نجم', state: 'skip', note: 'لا يوجد حادث مروري' },
  { label: 'تقدير', state: 'done', note: '450 ريال' },
  { label: 'اعتماد الموظف', state: 'done' },
  { label: 'موافقتك', state: 'now' },
]
