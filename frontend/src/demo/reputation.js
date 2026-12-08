// Demo-mode renter reputation (VITE_DEMO): same shape as the gateway's RenterReputation, keyed by renter id.
// U-003 trusted, U-004 new, U-005 needs attention, U-002 (the demo renter) trusted with one late return.
export const DEMO_REPUTATION = {
  'U-002': { renter_id: 'U-002', level: 'trusted', completed_rentals: 5, late_returns: 1, damaged_rentals: 0, fee_rentals: 1, cancellations: 0 },
  'U-003': { renter_id: 'U-003', level: 'trusted', completed_rentals: 6, late_returns: 0, damaged_rentals: 0, fee_rentals: 0, cancellations: 0 },
  'U-004': { renter_id: 'U-004', level: 'new', completed_rentals: 0, late_returns: 0, damaged_rentals: 0, fee_rentals: 0, cancellations: 0 },
  'U-005': { renter_id: 'U-005', level: 'watch', completed_rentals: 5, late_returns: 2, damaged_rentals: 1, fee_rentals: 2, cancellations: 0 },
}
