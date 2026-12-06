// Member 4 — top-down car outline for inspection blueprints. Use inside <svg viewBox="0 0 800 540">.
// Front on the left, the car's right side at the top. Styles: .bp-car in ui.css, view and damage dots in inspection/inspection.css.
export const BLUEPRINT_VIEWS = [
  { id: 'front', label: 'أمام', x: 40, y: 270 },
  { id: 'front_right', label: 'أمام يمين', x: 112, y: 112 },
  { id: 'right', label: 'يمين', x: 400, y: 92 },
  { id: 'rear_right', label: 'خلف يمين', x: 688, y: 112 },
  { id: 'rear', label: 'خلف', x: 762, y: 270 },
  { id: 'rear_left', label: 'خلف يسار', x: 688, y: 428 },
  { id: 'left', label: 'يسار', x: 400, y: 448 },
  { id: 'front_left', label: 'أمام يسار', x: 112, y: 428 },
]

export function CarOutline() {
  return (
    <g className="bp-car">
      <path d="M150,172 C108,178 90,212 88,270 C90,328 108,362 150,368 L640,368 C692,366 714,336 716,270 C714,204 692,174 640,172 Z" />
      <path d="M104,270 L252,270" className="bp-thin" strokeDasharray="4 6" />
      <path d="M268,196 L322,206 L322,334 L268,344 C252,310 252,230 268,196 Z" />
      <rect x="322" y="206" width="226" height="128" rx="10" />
      <path d="M548,206 L590,196 C606,230 606,310 590,344 L548,334 Z" />
      <path d="M322,172 L322,206 M440,172 L440,206 M558,172 L558,200 M322,334 L322,368 M440,334 L440,368 M558,340 L558,368" className="bp-thin" />
      <ellipse cx="300" cy="162" rx="16" ry="8" />
      <ellipse cx="300" cy="378" rx="16" ry="8" />
      <rect x="168" y="158" width="64" height="14" rx="5" className="bp-wheel" />
      <rect x="168" y="368" width="64" height="14" rx="5" className="bp-wheel" />
      <rect x="572" y="158" width="64" height="14" rx="5" className="bp-wheel" />
      <rect x="572" y="368" width="64" height="14" rx="5" className="bp-wheel" />
    </g>
  )
}
