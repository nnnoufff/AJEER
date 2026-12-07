// Member 1 — Arabic labels for the inspection pages. Values follow contracts/ajeer_contracts.

// Guided capture order: one walk around the car, starting at the front.
export const CAPTURE_ORDER = ['front', 'front_left', 'left', 'rear_left', 'rear', 'rear_right', 'right', 'front_right']

export const VIEW_LABEL = {
  front: 'الأمام', front_left: 'أمام يسار', left: 'اليسار', rear_left: 'خلف يسار',
  rear: 'الخلف', rear_right: 'خلف يمين', right: 'اليمين', front_right: 'أمام يمين',
}

// Framing matches how backend/vision maps a damage to a part (app/core/detect.py map_to_part).
export const VIEW_GUIDE = {
  front: 'قف قدّام السيارة في المنتصف، وخلّ الواجهة كاملة في الصورة من الكبوت إلى الصدام.',
  front_left: 'قف عند الزاوية الأمامية اليسرى، بحيث يبان الصدام الأمامي والجنب الأيسر مع بعض.',
  left: 'قف مقابل جهة السائق في المنتصف، وخلّ السيارة كاملة من الصدام الأمامي إلى الخلفي.',
  rear_left: 'قف عند الزاوية الخلفية اليسرى، بحيث يبان الصدام الخلفي والجنب الأيسر.',
  rear: 'قف خلف السيارة في المنتصف، وخلّ الشنطة والصدام الخلفي كاملين في الصورة.',
  rear_right: 'قف عند الزاوية الخلفية اليمنى، بحيث يبان الصدام الخلفي والجنب الأيمن.',
  right: 'قف مقابل جهة الراكب في المنتصف، وخلّ السيارة كاملة من الصدام الأمامي إلى الخلفي.',
  front_right: 'قف عند الزاوية الأمامية اليمنى، بحيث يبان الصدام الأمامي والجنب الأيمن.',
}

export const TYPE_LABEL = {
  scratch: 'خدش', dent: 'صدمة', crack: 'شرخ', broken_glass: 'زجاج مكسور', broken_lamp: 'مصباح مكسور', paint_damage: 'ضرر في الطلاء',
}

export const SEVERITY_LABEL = { minor: 'بسيط', medium: 'متوسط', severe: 'شديد' }

// [label, aj-tag tone]. needs_confirmation is never charged until staff confirm.
export const STATUS_TAG = {
  new: ['جديد', 'bad'],
  pre_existing: ['سابق', ''],
  needs_confirmation: ['يحتاج تأكيد', 'warn'],
  confirmed: ['مؤكد', 'bad'],
  rejected: ['مرفوض', ''],
}

// Return report (contracts gateway.ReportStatus).
export const REPORT_STATUS = {
  awaiting_office_review: 'بانتظار مراجعة المكتب',
  awaiting_renter: 'بانتظار موافقتك',
  disputed: 'معترض عليه',
  closed: 'مغلق',
}

export const RENTAL_STATUS = {
  requested: 'بانتظار المكتب', rejected: 'مرفوض', contracted: 'تم التعاقد', active: 'ساري', returned: 'تم التسليم', closed: 'مغلق',
}

const PART_BASE = {
  front_bumper: 'الصدام الأمامي', rear_bumper: 'الصدام الخلفي',
  front_fender: 'الرفرف الأمامي', rear_quarter_panel: 'الرفرف الخلفي',
  front_door: 'الباب الأمامي', rear_door: 'الباب الخلفي',
  front_wheel: 'العجلة الأمامية', rear_wheel: 'العجلة الخلفية', rocker_panel: 'العتبة الجانبية',
  front_window: 'النافذة الأمامية', rear_window: 'الزجاج الخلفي',
  windshield: 'الزجاج الأمامي', headlight: 'المصباح الأمامي', taillight: 'المصباح الخلفي',
  hood: 'الكبوت', trunk: 'الشنطة',
}

// 'rear_door_left' -> 'الباب الخلفي — يسار'. Unknown names are shown as they are.
export function partLabel(part = '') {
  const m = part.match(/^(.*)_(left|right)$/)
  const base = m ? m[1] : part
  const side = m ? (m[2] === 'left' ? 'يسار' : 'يمين') : null
  let name = PART_BASE[base]
  if (base === 'rear_window' && side) name = 'النافذة الخلفية' // side window, not the back glass
  if (!name) return part.replace(/_/g, ' ')
  return side ? `${name} — ${side}` : name
}

export const pct = (x) => `${Math.round((x ?? 0) * 100)}٪`
