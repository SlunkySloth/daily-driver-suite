export type Appliance = 'induction' | 'air_fryer' | 'no_cook';
export type MealSlot = 'breakfast' | 'lunch' | 'workout' | 'dinner';
export type DayOfWeek =
  | 'monday'
  | 'tuesday'
  | 'wednesday'
  | 'thursday'
  | 'friday'
  | 'saturday'
  | 'sunday';

export const DAYS_OF_WEEK: readonly DayOfWeek[] = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
] as const;

export const DAY_SHORT_LABEL: Record<DayOfWeek, string> = {
  monday: 'Mon',
  tuesday: 'Tue',
  wednesday: 'Wed',
  thursday: 'Thu',
  friday: 'Fri',
  saturday: 'Sat',
  sunday: 'Sun',
};

export const MEAL_SLOT_META: Record<MealSlot, { label: string; timeHint: string }> = {
  breakfast: { label: 'Breakfast', timeHint: '08:30 · Post-commute / pre-class' },
  lunch: { label: 'Lunch', timeHint: '13:30 · Induction base meal' },
  workout: { label: 'Pre / Post-Run', timeHint: '17:30 · Quick fuel' },
  dinner: { label: 'Dinner', timeHint: '20:30 · Air-fryer protein anchor' },
};

export const APPLIANCE_LABEL: Record<Appliance, string> = {
  induction: 'Induction',
  air_fryer: 'Air Fryer',
  no_cook: 'No-Cook',
};

export interface PantryItem {
  id: string;
  name: string;
  kcalPer100g: number;
  proteinPer100g: number;
  carbsPer100g: number;
  fatPer100g: number;
  costInrPer100g: number;
  appliance: Appliance;
  mealSlot: MealSlot;
  prepTip: string;
  minG: number;
  maxG: number;
  idealG: number;
  chickenOnlyDay?: boolean;
  enabled: boolean;
}

export interface AdherenceEntry {
  date: string; // YYYY-MM-DD
  day: DayOfWeek;
  hitCalories: boolean;
  hitProtein: boolean;
  bodyweightKg?: number;
  runKm?: number;
  kcalLogged: number;
  proteinLogged: number;
}

export interface UserConfig {
  targetKcal: number;
  targetProteinG: number;
  runDayBonusKcal: number;
  chickenDays: DayOfWeek[];
  runDays: DayOfWeek[];
  allowedAppliances: Appliance[];
}

export const DEFAULT_CONFIG: UserConfig = {
  targetKcal: 1957,
  targetProteinG: 100,
  runDayBonusKcal: 250,
  chickenDays: ['wednesday', 'sunday'],
  runDays: ['tuesday', 'thursday', 'sunday'],
  allowedAppliances: ['induction', 'air_fryer', 'no_cook'],
};

export const DEFAULT_PANTRY: PantryItem[] = [
  {
    id: 'whole_eggs',
    name: 'Whole Eggs (boiled / bhurji)',
    kcalPer100g: 143,
    proteinPer100g: 12.6,
    carbsPer100g: 0.7,
    fatPer100g: 9.5,
    costInrPer100g: 14,
    appliance: 'induction',
    mealSlot: 'breakfast',
    prepTip: 'Hard-boil 10 min on induction (800W) or scramble with onion & pepper. ~50g = 1 large egg.',
    minG: 100,
    maxG: 200,
    idealG: 150,
    enabled: true,
  },
  {
    id: 'egg_whites',
    name: 'Egg Whites (extra)',
    kcalPer100g: 52,
    proteinPer100g: 10.9,
    carbsPer100g: 0.7,
    fatPer100g: 0.2,
    costInrPer100g: 18,
    appliance: 'induction',
    mealSlot: 'breakfast',
    prepTip: 'Fold into breakfast bhurji for lean protein without pushing fat budget.',
    minG: 0,
    maxG: 150,
    idealG: 65,
    enabled: true,
  },
  {
    id: 'toned_milk',
    name: 'Toned Milk',
    kcalPer100g: 58,
    proteinPer100g: 3.1,
    carbsPer100g: 4.8,
    fatPer100g: 3.0,
    costInrPer100g: 6,
    appliance: 'no_cook',
    mealSlot: 'breakfast',
    prepTip: 'Simmer with rolled oats or drink cold post-workout.',
    minG: 200,
    maxG: 500,
    idealG: 300,
    enabled: true,
  },
  {
    id: 'rolled_oats',
    name: 'Rolled Oats',
    kcalPer100g: 379,
    proteinPer100g: 13.2,
    carbsPer100g: 67.7,
    fatPer100g: 6.5,
    costInrPer100g: 18,
    appliance: 'induction',
    mealSlot: 'breakfast',
    prepTip: 'Cook 5 min on induction with toned milk, salt or cinnamon.',
    minG: 40,
    maxG: 100,
    idealG: 60,
    enabled: true,
  },
  {
    id: 'soya_chunks',
    name: 'Soya Chunks (dry weight)',
    kcalPer100g: 345,
    proteinPer100g: 52.0,
    carbsPer100g: 33.0,
    fatPer100g: 0.5,
    costInrPer100g: 15,
    appliance: 'induction',
    mealSlot: 'lunch',
    prepTip: 'Boil 6 min on induction, squeeze dry, sauté with spices or crisp in air fryer 8 min @ 180°C.',
    minG: 25,
    maxG: 75,
    idealG: 50,
    enabled: true,
  },
  {
    id: 'white_rice',
    name: 'White Rice (raw weight)',
    kcalPer100g: 360,
    proteinPer100g: 6.8,
    carbsPer100g: 79.0,
    fatPer100g: 0.6,
    costInrPer100g: 7.5,
    appliance: 'induction',
    mealSlot: 'lunch',
    prepTip: 'Cook 1:2 water ratio covered on induction (12 min at 600W).',
    minG: 50,
    maxG: 180,
    idealG: 100,
    enabled: true,
  },
  {
    id: 'moong_dal',
    name: 'Yellow Moong Dal (raw)',
    kcalPer100g: 347,
    proteinPer100g: 24.0,
    carbsPer100g: 59.9,
    fatPer100g: 1.2,
    costInrPer100g: 14,
    appliance: 'induction',
    mealSlot: 'lunch',
    prepTip: 'Pressure cook 2 whistles on induction with haldi, jeera & garlic.',
    minG: 0,
    maxG: 70,
    idealG: 40,
    enabled: true,
  },
  {
    id: 'curd',
    name: 'Low-Fat Curd / Dahi',
    kcalPer100g: 61,
    proteinPer100g: 3.5,
    carbsPer100g: 4.7,
    fatPer100g: 3.3,
    costInrPer100g: 9,
    appliance: 'no_cook',
    mealSlot: 'lunch',
    prepTip: 'Side with lunch rice/dal or base for air-fryer tikka marinade.',
    minG: 50,
    maxG: 200,
    idealG: 120,
    enabled: true,
  },
  {
    id: 'banana',
    name: 'Banana',
    kcalPer100g: 89,
    proteinPer100g: 1.1,
    carbsPer100g: 22.8,
    fatPer100g: 0.3,
    costInrPer100g: 7,
    appliance: 'no_cook',
    mealSlot: 'workout',
    prepTip: '30 min before a 5K/10K run or gym session — zero prep.',
    minG: 0,
    maxG: 150,
    idealG: 100,
    enabled: true,
  },
  {
    id: 'peanut_butter',
    name: 'Natural Peanut Butter',
    kcalPer100g: 588,
    proteinPer100g: 25.0,
    carbsPer100g: 20.0,
    fatPer100g: 50.0,
    costInrPer100g: 42,
    appliance: 'no_cook',
    mealSlot: 'workout',
    prepTip: 'Swirl into oats or pair with banana post-run.',
    minG: 0,
    maxG: 25,
    idealG: 10,
    enabled: true,
  },
  {
    id: 'chicken_breast',
    name: 'Air-Fried Chicken Breast (raw)',
    kcalPer100g: 165,
    proteinPer100g: 31.0,
    carbsPer100g: 0.0,
    fatPer100g: 3.6,
    costInrPer100g: 34,
    appliance: 'air_fryer',
    mealSlot: 'dinner',
    prepTip: 'Marinate 15 min (curd, garlic, chili, lemon), air fry 14 min @ 195°C, flip at 7 min.',
    minG: 150,
    maxG: 260,
    idealG: 200,
    chickenOnlyDay: true,
    enabled: true,
  },
  {
    id: 'paneer',
    name: 'Air-Fried Paneer',
    kcalPer100g: 265,
    proteinPer100g: 18.3,
    carbsPer100g: 1.2,
    fatPer100g: 20.8,
    costInrPer100g: 44,
    appliance: 'air_fryer',
    mealSlot: 'dinner',
    prepTip: 'Cube, coat with curd + tikka spice, air fry 12 min @ 190°C (shake halfway).',
    minG: 0,
    maxG: 160,
    idealG: 100,
    enabled: true,
  },
  {
    id: 'atta_roti',
    name: 'Whole-Wheat Atta (for rotis)',
    kcalPer100g: 341,
    proteinPer100g: 12.1,
    carbsPer100g: 69.4,
    fatPer100g: 1.7,
    costInrPer100g: 5.5,
    appliance: 'induction',
    mealSlot: 'dinner',
    prepTip: '2–3 rotis on induction flat tawa (~30g atta per roti).',
    minG: 0,
    maxG: 120,
    idealG: 60,
    enabled: true,
  },
  {
    id: 'cooking_oil',
    name: 'Cooking Oil / Ghee',
    kcalPer100g: 884,
    proteinPer100g: 0.0,
    carbsPer100g: 0.0,
    fatPer100g: 100.0,
    costInrPer100g: 18,
    appliance: 'induction',
    mealSlot: 'dinner',
    prepTip: 'Measure strictly by teaspoon (~5g) for bhurji sauté & air-fryer spray.',
    minG: 5,
    maxG: 15,
    idealG: 5,
    enabled: true,
  },
];

export function getTodayDayOfWeek(): DayOfWeek {
  const jsDay = new Date().getDay(); // 0 = Sun
  const map: DayOfWeek[] = [
    'sunday',
    'monday',
    'tuesday',
    'wednesday',
    'thursday',
    'friday',
    'saturday',
  ];
  return map[jsDay] ?? 'monday';
}
