// Member 3 (Hassan) — TODO: build this page. API: searchCars() in src/api/gateway.js
import { Placeholder } from '../ui/index.js'

export default function CarSearch() {
  return (
    <Placeholder
      owner="حسن"
      title="ابحث وقارن بين المكاتب"
      lead="سيارات من كل المكاتب، مع السعر والتأمين ونسبة التحمّل."
      todo={[
        'فلاتر: المدينة، التواريخ، الفئة، الميزانية اليومية',
        'نتائج من أرخص لأغلى، مع اسم المكتب ونوع التأمين ونسبة التحمّل',
        'إذا ما فيه شي بالميزانية: عرض البدائل الأقرب مع توضيح',
        'كل بطاقة تفتح تفاصيل السيارة',
      ]}
    />
  )
}
