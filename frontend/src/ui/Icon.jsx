// Member 4 — small inline icons. Use as {Icon.arrow}. Arrows point left: "forward" in RTL.
const stroke = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' }

export const Icon = {
  arrow: <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path {...stroke} d="M19 12H5m6-6-6 6 6 6" /></svg>,
  lock: <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path fill="currentColor" d="M7 10V7a5 5 0 0 1 10 0v3h1a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1h1Zm2 0h6V7a3 3 0 0 0-6 0v3Z" /></svg>,
  menu: <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path {...stroke} d="M4 8h16M4 16h16" /></svg>,
  close: <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path {...stroke} d="M6 6l12 12M18 6 6 18" /></svg>,
  check: <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path {...stroke} strokeWidth="2.4" d="M5 12l5 5 9-10" /></svg>,
  plus: <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path {...stroke} d="M12 5v14M5 12h14" /></svg>,
}
