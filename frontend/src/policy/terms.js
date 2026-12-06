// Member 2 — Arabic labels for PolicyTerms and policy-service error codes.

const sar = (v) => `${Number(v).toLocaleString('en-US')} ريال`

export const TERM_ROWS = [
  { key: 'insurance_type', label: 'نوع التأمين', fmt: (v) => ({ comprehensive: 'شامل', third_party: 'ضد الغير' })[v] ?? v },
  { key: 'deductible_sar', label: 'نسبة التحمّل', fmt: (v) => `${sar(v)} لكل حادث` },
  { key: 'daily_rate_sar', label: 'الأجرة اليومية', fmt: sar },
  { key: 'min_driver_age', label: 'أقل عمر للسائق', fmt: (v) => `${v} سنة` },
  { key: 'additional_drivers_allowed', label: 'سائق إضافي', fmt: (v) => (v ? 'مسموح' : 'غير مسموح') },
  { key: 'extension_notice_hours', label: 'طلب التمديد', fmt: (v) => `قبل ${v} ساعة على الأقل` },
  { key: 'late_fee_per_hour_sar', label: 'رسوم التأخير', fmt: (v) => `${sar(v)} لكل ساعة` },
  { key: 'early_return_refund', label: 'الإرجاع المبكر', fmt: (v) => (v ? 'تُسترد الأيام المتبقية' : 'لا تُسترد الأيام المتبقية') },
]

export const EXCLUSIONS = {
  unlisted_driver: 'قيادة شخص غير مسجّل في العقد',
  driving_outside_ksa: 'القيادة خارج المملكة',
  off_road_use: 'القيادة في الطرق غير المعبّدة',
  drunk_driving: 'القيادة تحت تأثير مسكر أو مخدر',
  racing: 'السباقات والتفحيط',
  commercial_use: 'الاستخدام التجاري أو نقل الركاب بأجر',
}

const ERRORS = {
  unsupported_file: 'نوع الملف غير مدعوم. ارفع ملف PDF أو صورة (PNG أو JPG أو TIFF) أو ملفًا نصيًا.',
  empty_file: 'الملف فاضي. اختر الملف الصحيح.',
  invalid_pdf: 'ما قدرنا نفتح الملف. تأكد إنه PDF سليم.',
  invalid_image: 'ما قدرنا نقرأ الصورة. جرّب صورة ثانية.',
  invalid_text: 'الملف النصي لازم يكون بترميز UTF-8.',
  encrypted_pdf: 'الملف محمي بكلمة مرور. ارفع نسخة بدون حماية.',
  no_text: 'ما لقينا نص في الملف. إذا كان ممسوحًا ضوئيًا، ارفع نسخة أوضح.',
  ocr_unavailable: 'قراءة الوثائق الممسوحة ضوئيًا غير متاحة على الخادم حاليًا. تواصل مع الدعم الفني.',
  ocr_language_missing: 'قراءة النص العربي غير متاحة على الخادم حاليًا. تواصل مع الدعم الفني.',
  ocr_failed: 'تعذّرت قراءة الوثيقة. جرّب نسخة أوضح.',
  insurance_type_not_found: 'ما قدرنا نحدد نوع التأمين (شامل أو ضد الغير) من الوثيقة. تأكد إن الوثيقة تذكره صراحة، ثم ارفعها مرة ثانية.',
  file_too_large: 'حجم الملف أكبر من المسموح (25 ميجابايت).',
  embeddings_unavailable: 'خدمة البحث في الوثيقة غير جاهزة الحين. جرّب بعد شوي.',
  invalid_company_id: 'رقم الشركة غير صحيح.',
  terms_not_found: 'ما فيه وثيقة سياسة مرفوعة لهذه الشركة إلى الآن.',
  policy_not_found: 'ما فيه وثيقة سياسة مرفوعة لهذه الشركة إلى الآن.',
  empty_question: 'اكتب سؤالك أول.',
  network: 'صار خطأ في الاتصال. جرّب مرة ثانية.',
}

export const errorText = (e) => ERRORS[e?.code] ?? `صار خطأ غير متوقع${e?.code ? ` (${e.code})` : ''}. جرّب مرة ثانية.`

export const MAX_MB = 25
export const ACCEPT = '.pdf,.png,.jpg,.jpeg,.tif,.tiff,.webp,.bmp,.txt'
