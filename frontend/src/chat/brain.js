// Member 4 — Ask AJEER demo brain: runs in the browser with the demo store (the real agent is the gateway /chat).
// Same rules as the real agent: tools compute every number, every policy answer cites a clause or sets needs_staff,
// and it never books: it returns offers and a booking draft, the renter presses confirm.
import { OFFICES } from '../demo/data.js'
import { plus, toIso } from '../demo/dates.js'
import { days as countDays, fRange, num, officeOf, reportOf, sameDay, search } from '../demo/logic.js'

const norm = (s) => s
  .replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d))
  .replace(/[\u064B-\u0652]/g, '')
  .replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
  .toLowerCase()

const has = (t, ...words) => words.some((w) => t.includes(w))
const hourWord = (n) => (n === 1 ? 'ساعة' : n === 2 ? 'ساعتين' : n <= 10 ? `${n} ساعات` : `${n} ساعة`)
const dayWord = (n) => (n === 1 ? 'يوم' : n === 2 ? 'يومين' : n <= 10 ? `${n} أيام` : `${n} يوم`)

function parseDays(t) {
  const m = t.match(/(\d+)\s*(يوم|ايام|ليال|ليله)/)
  if (m) return Number(m[1])
  if (has(t, 'يومين')) return 2
  if (has(t, 'ثلاث')) return 3
  if (has(t, 'اربع')) return 4
  if (has(t, 'اسبوعين')) return 14
  if (has(t, 'اسبوع')) return 7
  if (has(t, 'ويكند', 'نهايه الاسبوع')) return 2
  return null
}
function parseBudget(t) {
  const n = [...t.matchAll(/\d+/g)].map((m) => Number(m[0])).filter((x) => x >= 80 && x <= 5000)
  return n[0] ?? null
}
function parseCat(t) {
  if (has(t, 'عائلي', 'عايلي', 'عيال', 'اهلي')) return 'family'
  if (has(t, 'رباعي', 'جيب', 'كروزر', 'لاندكروزر', 'كشته', 'suv')) return 'suv'
  if (has(t, 'سيدان', 'صغير')) return 'sedan'
  return null
}
function parseStart(t) {
  if (has(t, 'بعد بكره', 'بعد بكرا')) return 2
  if (has(t, 'بكره', 'بكرا', 'غدا')) return 1
  if (/(^|\s)(اليوم|الحين)/.test(t)) return 0 // not "باليوم" (per day)
  return 1
}

const TOPICS = [
  ['damage', ['تامين', 'شامل', 'ضد الغير', 'تحمل', 'خدش', 'صدم', 'ضرر', 'حادث']],
  ['late', ['تاخير', 'تاخرت', 'متاخر', 'اتاخر']],
  ['fuel', ['وقود', 'بنزين', 'تفويل', 'تانكي']],
  ['km', ['كيلو', 'كم مسموح', 'مسافه', 'عداد']],
  ['extend', ['تمديد', 'امدد', 'مدد', 'زياده يوم']],
  ['cancel', ['الغاء', 'الغي', 'كنسل']],
  ['drivers', ['سائق', 'يسوق', 'اخوي', 'سواق']],
]
const topicOf = (t) => TOPICS.find(([, w]) => has(t, ...w))?.[0]

function answerTopic(topic, office) {
  const t = office.terms
  const c = t.clauses[topic]
  const text = {
    damage: t.insurance === 'comprehensive'
      ? `تأمين ${office.name} شامل. عن أي ضرر جديد تدفع الأقل بين تكلفة الإصلاح و${num(t.deductible)} ريال.`
      : `تأمين ${office.name} ضد الغير. عن أي ضرر جديد في السيارة تدفع كامل تكلفة الإصلاح.`,
    late: `التأخير ${t.lateFeeHour} ريال عن كل ساعة، وبحد أقصى سعر يوم.`,
    fuel: `تسلّمها بنفس مستوى الوقود. كل ثُمن ناقص ${t.fuelFeeEighth} ريال.`,
    km: `${t.kmPerDay} كم لكل يوم، وكل كيلو زيادة ${t.extraKm} ريال.`,
    extend: c.text,
    cancel: c.text,
    drivers: c.text,
  }[topic]
  return { text, clauses: [c], tools: ['get_policy'] }
}

function compareTopic(topic) {
  const line = (o) => {
    const t = o.terms
    return {
      damage: t.insurance === 'comprehensive' ? `شامل، بحد أقصى ${num(t.deductible)} ريال` : 'ضد الغير، كامل التكلفة',
      late: `${t.lateFeeHour} ريال/ساعة`,
      fuel: `${t.fuelFeeEighth} ريال لكل ثُمن`,
      km: `${t.kmPerDay} كم/يوم`,
      extend: t.clauses.extend.text,
      cancel: t.clauses.cancel.text,
      drivers: t.clauses.drivers.text,
    }[topic]
  }
  return {
    text: 'كل مكتب له شروطه:',
    list: OFFICES.map((o) => `${o.name}: ${line(o)}`),
    clauses: OFFICES.map((o) => ({ ref: `${o.name} · ${o.terms.clauses[topic].ref}`, text: o.terms.clauses[topic].text })),
    tools: ['get_policy'],
  }
}

function findCars(t, state) {
  const n = parseDays(t) ?? 3
  const s = parseStart(t)
  const from = plus(s)
  const to = plus(s + n)
  const cat = parseCat(t)
  const budget = parseBudget(t)
  const r = search({ cars: state.cars, bookings: state.bookings, start: toIso(from), end: toIso(to), cat, budget })
  const offers = r.offers.slice(0, 3).map((o) => ({ ...o, link: `/checkout/${o.car.id}?from=${from}&to=${to}`, details: `/cars/${o.car.id}?from=${from}&to=${to}` }))
  if (!offers.length) return { text: 'ما لقيت سيارة متاحة بهالتواريخ. جرّب تواريخ ثانية.', tools: ['search_cars'] }
  const when = `${fRange(toIso(from), toIso(to))} (${dayWord(n)})`
  const text = r.alternatives
    ? `ما لقيت شي يطابق طلبك بالضبط لـ ${when}. هذي أقرب الخيارات:`
    : `لقيت ${r.offers.length === 1 ? 'سيارة وحدة' : r.offers.length === 2 ? 'سيارتين' : `${r.offers.length} سيارات`} لـ ${when}${budget ? ` بحدود ${num(budget)} باليوم` : ''}. هذي الأرخص:`
  const top = offers[0]
  return {
    text, offers, tools: ['search_cars'],
    draft: { car: top.car, office: top.office, from, to, total: top.total, link: top.link },
  }
}

function officeAnswer(t, state, officeId) {
  const cars = state.cars.filter((c) => c.office === officeId)
  const ids = new Set(cars.map((c) => c.id))
  const bk = state.bookings.filter((b) => ids.has(b.car))
  const count = (s) => cars.filter((c) => c.status === s).length
  if (has(t, 'طلب')) {
    const r = bk.filter((b) => b.status === 'requested')
    return { text: r.length ? `عندك ${r.length} طلبات بانتظار ردك: ${r.map((b) => b.renter).join('، ')}.` : 'ما عندك طلبات جديدة.', tools: ['office_dashboard'], link: { to: '/office/bookings', label: 'افتح الحجوزات' } }
  }
  if (has(t, 'ترجع', 'راجعه', 'رجوع')) {
    const r = bk.filter((b) => b.status === 'active' && (sameDay(b.end) || new Date(b.end) < new Date()))
    return { text: r.length ? `${r.length} ${r.length === 1 ? 'سيارة ترجع' : 'سيارات ترجع'} اليوم: ${r.map((b) => `${b.renter} (${state.cars.find((c) => c.id === b.car).name})`).join('، ')}.` : 'ما فيه سيارات راجعة اليوم.', tools: ['office_dashboard'] }
  }
  if (has(t, 'مراجع', 'تقرير', 'ضرر', 'اضرار')) {
    const r = bk.filter((b) => b.report?.status === 'awaiting_office_review')
    return { text: r.length ? `${r.length} ${r.length === 1 ? 'تقرير' : 'تقارير'} بانتظار مراجعتك.` : 'ما فيه تقارير بانتظارك.', tools: ['office_dashboard'], link: r[0] && { to: `/office/review/${r[0].id}`, label: 'راجع الحين' } }
  }
  if (has(t, 'دخل', 'ايراد', 'مبيعات', 'كم سوينا')) {
    const m = new Date().getMonth()
    const sum = bk.filter((b) => b.paid && b.status !== 'rejected' && new Date(b.start).getMonth() === m).reduce((s, b) => s + state.cars.find((c) => c.id === b.car).price * countDays(b.start, b.end), 0)
    return { text: `دخل الحجوزات هالشهر ${num(sum)} ريال.`, tools: ['office_dashboard'] }
  }
  if (has(t, 'سياره', 'سيارات', 'مؤجر', 'متاح', 'اسطول', 'صيانه')) {
    return { text: `عندك ${cars.length} سيارات: ${count('rented')} مؤجرة، ${count('available')} متاحة، ${count('awaiting_review')} بانتظار المراجعة، ${count('maintenance')} في الصيانة.`, tools: ['office_dashboard'] }
  }
  return null
}

// ctx: { mode: market | car | rental | office, carId, rentalId, officeId }
export function think(message, ctx, state) {
  const t = norm(message)
  const car = ctx.carId && state.cars.find((c) => c.id === ctx.carId)
  const rental = ctx.rentalId && state.bookings.find((b) => b.id === ctx.rentalId)
  const rentalCar = rental && state.cars.find((c) => c.id === rental.car)
  const office = ctx.mode === 'office' ? officeOf(ctx.officeId) : officeOf((rentalCar ?? car)?.office)

  if (ctx.mode === 'office') {
    const a = officeAnswer(t, state, ctx.officeId)
    if (a) return a
    const topic = topicOf(t)
    if (topic) return answerTopic(topic, office)
    return { text: 'ما عندي جواب أكيد لهالسؤال. أقدر أعطيك الطلبات، الراجعة اليوم، التقارير، الأسطول، أو الدخل.', needsStaff: false, tools: [] }
  }

  // During a rental: extension cost and the report
  if (rental) {
    if (has(t, 'تمديد', 'امدد', 'مدد')) {
      const n = parseDays(t) ?? 1
      return { text: `التمديد ${dayWord(n)} بـ ${num(n * rentalCar.price)} ريال (${num(rentalCar.price)} لليوم).`, clauses: [office.terms.clauses.extend], tools: ['get_rental', 'get_policy'] }
    }
    if (has(t, 'تقرير', 'كم علي', 'المبلغ') && rental.report) {
      const r = reportOf(rental)
      return { text: `تقرير الإرجاع: ${num(r.total)} ريال.`, tools: ['get_report'], link: { to: `/report/${rental.id}`, label: 'افتح التقرير' } }
    }
    if (has(t, 'موعد', 'متى ارجع', 'متى اسلم')) return { text: `موعد الإرجاع ${fRange(rental.start, rental.end).split(' – ')[1]} الساعة 10 الصباح، عند ${office.name}.`, tools: ['get_rental'] }
  }

  const topic = topicOf(t)
  const hours = t.match(/(\d+)\s*ساع/)?.[1] ?? (has(t, 'ساعتين') ? 2 : has(t, 'ساعه') ? 1 : null)
  if (topic === 'late' && office && hours) {
    const price = (rentalCar ?? car)?.price
    const fee = Math.min(hours * office.terms.lateFeeHour, price ?? Infinity)
    return { text: `${hourWord(Number(hours))} تأخير = ${num(fee)} ريال (${office.terms.lateFeeHour} ريال للساعة، وبحد أقصى سعر يوم).`, clauses: [office.terms.clauses.late], tools: ['get_policy', 'compute_fees'] }
  }
  // Returning the car is not a car search ("ابي ارجع السياره" has "ابي" and "سياره"): seen in testing.
  if (has(t, 'ارجع', 'ارجاع', 'ارجعها', 'اسلم', 'اسلمها', 'تسليم', 'ارد السياره', 'رجعت السياره')) {
    if (!rental) {
      return { text: 'الإرجاع يكون من حجزك: افتح «حجوزاتي» واختر الحجز النشط، وتصوّر السيارة من 8 زوايا والمكتب يستلمها ويفحصها.', tools: [], link: { to: '/my/bookings', label: 'افتح حجوزاتي' } }
    }
    return {
      text: `تقدر ترجعها الحين: صوّر السيارة من 8 زوايا في صفحة الإرجاع، و${office.name} يستلمها ويفحصها. هل ترجع لك قيمة الأيام الباقية؟ شروط المكتب ما تذكر الإرجاع المبكر، فحوّلت سؤالك لموظف المكتب.`,
      needsStaff: true, tools: ['get_rental', 'get_policy'], link: { to: `/return/${rental.id}`, label: 'ابدأ الإرجاع' },
    }
  }
  const wantsCar = has(t, 'ابي', 'ابغي', 'ابغى', 'دور', 'ابحث', 'سياره', 'سيارات', 'باليوم', 'ميزانيه', 'متاح') || parseBudget(t) || parseCat(t)
  if (wantsCar && !(topic && office)) return findCars(t, state)
  if (topic) return office ? answerTopic(topic, office) : compareTopic(topic)
  if (has(t, 'يتاكد', 'احجز', 'الحجز', 'ادفع', 'الدفع')) {
    return { text: 'تختار السيارة وتدفع، ويوصل طلبك للمكتب. إذا قبله يتأكد الحجز ويتصدر العقد، وإذا رفضه يرجع لك المبلغ كامل.', tools: [] }
  }
  if (has(t, 'استلم', 'تصوير', 'صور', 'كاميرا')) {
    return { text: 'عند الاستلام تصوّر السيارة من 8 زوايا من جوالك، والصور تنقفل بالوقت. عند الإرجاع نفس الزوايا، والكاميرا تقارن وتطلع أي ضرر جديد. الموظف يراجع قبل أي مبلغ.', tools: [] }
  }
  return { text: 'ما عندي جواب أكيد لهالسؤال. حوّلته لموظف المكتب ويرد عليك.', needsStaff: true, tools: [] }
}

// A scratch photo during the rental: the contract cap and the clause. Information only: it never opens a report.
export function photoAnswer(ctx, state) {
  const rental = ctx.rentalId && state.bookings.find((b) => b.id === ctx.rentalId)
  if (!rental) return { text: 'أرسل صورة الخدش من حجزك النشط عشان أعطيك اللي في عقدك.', tools: [] }
  const office = officeOf(state.cars.find((c) => c.id === rental.car).office)
  const t = office.terms
  return {
    text: t.insurance === 'comprehensive'
      ? `انحفظت الصورة بالوقت. تأمينك شامل: لو انحسب هالضرر عليك، أقصى مبلغ ${num(t.deductible)} ريال. المبلغ الفعلي يتحدد بعد الإرجاع من فاتورة الإصلاح.`
      : `انحفظت الصورة بالوقت. تأمينك ضد الغير: لو انحسب هالضرر عليك، تدفع كامل تكلفة الإصلاح من فاتورة الورشة بعد الإرجاع.`,
    clauses: [t.clauses.damage], tools: ['lock_photo', 'get_policy'], info: true,
  }
}
