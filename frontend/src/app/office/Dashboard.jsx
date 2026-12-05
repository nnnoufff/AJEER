// Member 4 (Nouf) — TODO: build this page. API: officeDashboard() in src/api/gateway.js
import { Placeholder } from '../../ui/index.js'

export default function Dashboard() {
  return (
    <Placeholder
      owner="نوف"
      title="داشبورد المكتب"
      lead="يومك في المكتب بنظرة وحدة."
      todo={[
        'اليوم: السيارات الطالعة والسيارات الراجعة',
        'زر استلمت السيارة لكل سيارة راجعة',
        'الطلبات الجديدة: قبول أو رفض',
        'الأسطول: متاحة، مؤجرة، بانتظار المراجعة، صيانة',
        'تقارير الإرجاع اللي تنتظر المراجعة',
      ]}
    />
  )
}
