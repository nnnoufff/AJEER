// Member 3 — TODO: the return report (route /report/:rentalId). For each damage: photos, new / pre-existing,
// who pays, the clause, the repair cost the office entered and the renter's amount (capped by the contract).
// Then the fees (late return, fuel, extra km) and the total. Renter: pay (accept) or dispute with a reason.
// AJEER never estimates a repair cost. Design reference: /reference/report.
// API: getReport(), pay(rentalId, 'return_report'), disputeReport() in src/api/gateway.js
export default function Settlement() {
  return <main style={{ padding: 16 }}><h1>Return report</h1><p>TODO</p></main>
}
