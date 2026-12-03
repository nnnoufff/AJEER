// Labels and blueprint positions for car parts and views.
// Coordinates are in the car's own frame (800 x 480); CarBlueprint offsets them into its viewBox. The car faces left (front at small x),
// so the car's RIGHT side is at the top and its LEFT side is at the bottom.

export const PART_LABELS = {
  front_bumper: 'الصدام الأمامي',
  hood: 'الكبوت',
  windshield: 'الزجاج الأمامي',
  roof: 'السقف',
  rear_window: 'الزجاج الخلفي',
  trunk: 'الشنطة',
  rear_bumper: 'الصدام الخلفي',
  front_fender_right: 'الرفرف الأمامي الأيمن',
  front_door_right: 'الباب الأمامي الأيمن',
  rear_door_right: 'الباب الخلفي الأيمن',
  rear_fender_right: 'الرفرف الخلفي الأيمن',
  front_fender_left: 'الرفرف الأمامي الأيسر',
  front_door_left: 'الباب الأمامي الأيسر',
  rear_door_left: 'الباب الخلفي الأيسر',
  rear_fender_left: 'الرفرف الخلفي الأيسر',
}

export const TYPE_LABELS = {
  scratch: 'خدش',
  dent: 'انبعاج',
  crack: 'شرخ',
  broken_glass: 'كسر زجاج',
  broken_lamp: 'كسر إضاءة',
  paint_damage: 'ضرر طلاء',
}

export const SEVERITY_LABELS = { minor: 'بسيط', medium: 'متوسط', severe: 'كبير' }

export const VIEW_LABELS = {
  front: 'الأمام',
  rear: 'الخلف',
  right: 'الجانب الأيمن',
  left: 'الجانب الأيسر',
  front_right: 'أمام يمين',
  front_left: 'أمام يسار',
  rear_right: 'خلف يمين',
  rear_left: 'خلف يسار',
}

const TOP = 150 // y of points on the right side (top edge of the car)
const BOTTOM = 330 // y of points on the left side
const MID = 240

export const PART_POINTS = {
  front_bumper: [100, MID],
  hood: [190, MID],
  windshield: [290, MID],
  roof: [435, MID],
  rear_window: [575, MID],
  trunk: [650, MID],
  rear_bumper: [706, MID],
  front_fender_right: [200, TOP],
  front_door_right: [380, TOP - 2],
  rear_door_right: [495, TOP - 2],
  rear_fender_right: [610, TOP],
  front_fender_left: [200, BOTTOM],
  front_door_left: [380, BOTTOM + 2],
  rear_door_left: [495, BOTTOM + 2],
  rear_fender_left: [610, BOTTOM],
}

const VIEW_POINTS = {
  front: [100, MID],
  rear: [706, MID],
  right: [440, TOP],
  left: [440, BOTTOM],
  front_right: [165, 170],
  front_left: [165, 310],
  rear_right: [650, 170],
  rear_left: [650, 310],
}

export function pointFor(damage) {
  return PART_POINTS[damage.part] ?? VIEW_POINTS[damage.view] ?? [400, MID]
}

export function partLabel(damage) {
  return PART_LABELS[damage.part] ?? VIEW_LABELS[damage.view] ?? damage.part
}
