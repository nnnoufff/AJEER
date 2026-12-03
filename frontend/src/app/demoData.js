// Demo data for the dashboard until the gateway exposes list endpoints. Member 4.
export const BRANCH = { name: 'فرع العليا', office_id: 'OFF-07' }

export const KPIS = [
  { label: 'استلامات اليوم', value: '14', note: '3 متبقية' },
  { label: 'إرجاعات اليوم', value: '11', note: '2 فيها أضرار جديدة' },
  { label: 'مطالبات مفتوحة', value: '5', note: '2 بانتظار تقدير', tone: 'accent' },
  { label: 'سيارات متاحة', value: '38', note: 'من 62' },
]

export const RENTALS = [
  { rental_id: 'R-2026-0412', tajeer: 'TJ-88213410', car: 'تويوتا كامري 2025', plate: 'أ ب ج 1234', renter: 'م. العتيبي', insurance_type: 'comprehensive', due: 'اليوم 18:00', status: 'returning' },
  { rental_id: 'R-2026-0409', tajeer: 'TJ-88213377', car: 'هيونداي إلنترا 2024', plate: 'د ر س 5521', renter: 'س. القحطاني', insurance_type: 'third_party', due: 'اليوم 20:30', status: 'active' },
  { rental_id: 'R-2026-0398', tajeer: 'TJ-88212950', car: 'نيسان باترول 2024', plate: 'ط ع ق 7730', renter: 'ر. الدوسري', insurance_type: 'comprehensive', due: 'أمس', status: 'claim' },
  { rental_id: 'R-2026-0391', tajeer: 'TJ-88212801', car: 'كيا K5 2025', plate: 'ل م ن 3310', renter: 'ع. الشهري', insurance_type: 'comprehensive', due: 'غدًا 10:00', status: 'active' },
  { rental_id: 'R-2026-0385', tajeer: 'TJ-88212644', car: 'تويوتا يارس 2025', plate: 'ه و ي 9042', renter: 'ن. الحربي', insurance_type: 'third_party', due: 'غدًا 16:00', status: 'active' },
]

export const STATUS = {
  active: { label: 'نشط', tone: 'neutral' },
  returning: { label: 'إرجاع اليوم', tone: 'warn' },
  claim: { label: 'مطالبة مفتوحة', tone: 'accent' },
}

export const INSURANCE = { comprehensive: 'شامل', third_party: 'ضد الغير' }
