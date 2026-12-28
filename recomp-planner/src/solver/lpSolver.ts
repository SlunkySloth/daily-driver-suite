import {
  DAYS_OF_WEEK,
  type Appliance,
  type DayOfWeek,
  type MealSlot,
  type PantryItem,
  type UserConfig,
} from '../data/pantry';

export interface PlannedFood {
  id: string;
  name: string;
  grams: number;
  kcal: number;
  proteinG: number;
  carbsG: number;
  fatG: number;
  costInr: number;
  appliance: Appliance;
  mealSlot: MealSlot;
  prepTip: string;
  locked: boolean;
}

export interface DailyPlan {
  day: DayOfWeek;
  isChickenDay: boolean;
  isRunDay: boolean;
  targetKcal: number;
  targetProteinG: number;
  totalKcal: number;
  totalProteinG: number;
  totalCarbsG: number;
  totalFatG: number;
  totalCostInr: number;
  foods: PlannedFood[];
}

export interface SolveOptions {
  day: DayOfWeek;
  config: UserConfig;
  pantry: PantryItem[];
  lockedGrams?: Record<string, number>;
  excludedIds?: Set<string>;
}

export interface GroceryItem {
  id: string;
  name: string;
  grams: number;
  costInr: number;
  appliance: Appliance;
  daysUsed: number;
}

function roundToStep(value: number, step: number): number {
  return Math.round(value / step) * step;
}

function clamp(val: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, val));
}

function computeTotals(pantry: PantryItem[], grams: number[]) {
  let kcal = 0;
  let protein = 0;
  let carbs = 0;
  let fat = 0;
  let cost = 0;
  for (let i = 0; i < pantry.length; i++) {
    const f = grams[i] / 100;
    kcal += pantry[i].kcalPer100g * f;
    protein += pantry[i].proteinPer100g * f;
    carbs += pantry[i].carbsPer100g * f;
    fat += pantry[i].fatPer100g * f;
    cost += pantry[i].costInrPer100g * f;
  }
  return { kcal, protein, carbs, fat, cost };
}

function objectiveLoss(
  pantry: PantryItem[],
  grams: number[],
  ideals: number[],
  targetKcal: number,
  targetProtein: number,
): number {
  const { kcal, protein, fat, cost } = computeTotals(pantry, grams);
  const kcalErr = kcal - targetKcal;
  const protUnder = Math.max(0, targetProtein - protein);
  const protOver = Math.max(0, protein - (targetProtein + 18));
  const fatUnder = Math.max(0, 40 - fat);
  const fatOver = Math.max(0, fat - 68);

  let varietyPenalty = 0;
  for (let i = 0; i < pantry.length; i++) {
    const d = (grams[i] - ideals[i]) / 100;
    varietyPenalty += d * d;
  }

  return (
    0.045 * kcalErr * kcalErr +
    32.0 * protUnder * protUnder +
    0.9 * protOver * protOver +
    2.5 * fatUnder * fatUnder +
    1.8 * fatOver * fatOver +
    0.35 * cost +
    14.0 * varietyPenalty
  );
}

/**
 * Pure TypeScript bounded convex macro optimizer (Projected Coordinate Descent +
 * discrete 5g kitchen-rounding polish). Converges in <1ms completely offline.
 */
export function optimizeDailyPlan({
  day,
  config,
  pantry,
  lockedGrams = {},
  excludedIds = new Set<string>(),
}: SolveOptions): DailyPlan {
  const isChickenDay = config.chickenDays.includes(day);
  const isRunDay = config.runDays.includes(day);
  const targetKcal = config.targetKcal + (isRunDay ? config.runDayBonusKcal : 0);
  const targetProtein = config.targetProteinG;
  const allowedAppliances = new Set(config.allowedAppliances);

  const n = pantry.length;
  const lo = new Array<number>(n).fill(0);
  const hi = new Array<number>(n).fill(0);
  const ideals = new Array<number>(n).fill(0);
  const grams = new Array<number>(n).fill(0);
  const isLocked = new Array<boolean>(n).fill(false);

  for (let i = 0; i < n; i++) {
    const item = pantry[i];
    const blocked =
      !item.enabled ||
      excludedIds.has(item.id) ||
      !allowedAppliances.has(item.appliance) ||
      (item.chickenOnlyDay && !isChickenDay);

    if (blocked) {
      lo[i] = 0;
      hi[i] = 0;
      ideals[i] = 0;
      grams[i] = 0;
      continue;
    }

    if (Object.prototype.hasOwnProperty.call(lockedGrams, item.id)) {
      const fixed = Math.max(0, lockedGrams[item.id]);
      lo[i] = fixed;
      hi[i] = fixed;
      ideals[i] = fixed;
      grams[i] = fixed;
      isLocked[i] = true;
      continue;
    }

    let minVal = item.minG;
    let maxVal = item.maxG;
    let idealVal = item.idealG;

    // On veg days, keep air-fried paneer active as evening protein anchor
    if (item.id === 'paneer' && !isChickenDay && allowedAppliances.has('air_fryer')) {
      minVal = Math.max(minVal, 80);
      idealVal = 110;
    }
    // On chicken days, reduce paneer so dinner stays lean & realistic
    if (item.id === 'paneer' && isChickenDay) {
      maxVal = Math.min(maxVal, 60);
      idealVal = 0;
    }
    // On run days, nudge carb staples slightly higher for glycogen replenishment
    if (isRunDay && (item.id === 'white_rice' || item.id === 'rolled_oats' || item.id === 'banana')) {
      idealVal = Math.min(maxVal, idealVal + 25);
    }

    lo[i] = Math.min(minVal, maxVal);
    hi[i] = Math.max(minVal, maxVal);
    ideals[i] = clamp(idealVal, lo[i], hi[i]);
    grams[i] = ideals[i];
  }

  // Continuous projected coordinate descent via golden-section / step-shrinking 1D line search
  const stepSizes = [25, 10, 4, 1.5, 0.5];
  for (const step of stepSizes) {
    for (let sweep = 0; sweep < 22; sweep++) {
      let improved = false;
      for (let i = 0; i < n; i++) {
        if (hi[i] <= lo[i] || isLocked[i]) continue;
        const baseVal = grams[i];
        let bestVal = baseVal;
        let bestLoss = objectiveLoss(pantry, grams, ideals, targetKcal, targetProtein);

        for (const delta of [-step, step]) {
          const cand = clamp(baseVal + delta, lo[i], hi[i]);
          if (cand === baseVal) continue;
          grams[i] = cand;
          const loss = objectiveLoss(pantry, grams, ideals, targetKcal, targetProtein);
          if (loss < bestLoss - 1e-6) {
            bestLoss = loss;
            bestVal = cand;
            improved = true;
          }
        }
        grams[i] = bestVal;
      }
      if (!improved) break;
    }
  }

  // Round unlocked items to practical 5g kitchen increments
  for (let i = 0; i < n; i++) {
    if (isLocked[i]) continue;
    grams[i] = clamp(roundToStep(grams[i], 5), lo[i], hi[i]);
    if (grams[i] < 5 && lo[i] === 0) grams[i] = 0;
  }

  // Discrete 5g greedy polish pass to keep post-rounding kcal & protein tight
  for (let iter = 0; iter < 30; iter++) {
    let bestLoss = objectiveLoss(pantry, grams, ideals, targetKcal, targetProtein);
    let bestIdx = -1;
    let bestCand = 0;

    for (let i = 0; i < n; i++) {
      if (hi[i] <= lo[i] || isLocked[i]) continue;
      const orig = grams[i];
      for (const delta of [-5, 5]) {
        const cand = clamp(orig + delta, lo[i], hi[i]);
        if (cand === orig) continue;
        grams[i] = cand;
        const loss = objectiveLoss(pantry, grams, ideals, targetKcal, targetProtein);
        if (loss < bestLoss - 1e-6) {
          bestLoss = loss;
          bestIdx = i;
          bestCand = cand;
        }
      }
      grams[i] = orig;
    }

    if (bestIdx === -1) break;
    grams[bestIdx] = bestCand;
  }

  const foods: PlannedFood[] = [];
  let totalKcal = 0;
  let totalProteinG = 0;
  let totalCarbsG = 0;
  let totalFatG = 0;
  let totalCostInr = 0;

  for (let i = 0; i < n; i++) {
    const g = Math.round(grams[i]);
    if (g < 5 && !isLocked[i]) continue;
    if (g <= 0) continue;
    const item = pantry[i];
    const factor = g / 100;
    const kcal = Math.round(item.kcalPer100g * factor * 10) / 10;
    const proteinG = Math.round(item.proteinPer100g * factor * 10) / 10;
    const carbsG = Math.round(item.carbsPer100g * factor * 10) / 10;
    const fatG = Math.round(item.fatPer100g * factor * 10) / 10;
    const costInr = Math.round(item.costInrPer100g * factor * 10) / 10;

    foods.push({
      id: item.id,
      name: item.name,
      grams: g,
      kcal,
      proteinG,
      carbsG,
      fatG,
      costInr,
      appliance: item.appliance,
      mealSlot: item.mealSlot,
      prepTip: item.prepTip,
      locked: isLocked[i],
    });
    totalKcal += kcal;
    totalProteinG += proteinG;
    totalCarbsG += carbsG;
    totalFatG += fatG;
    totalCostInr += costInr;
  }

  return {
    day,
    isChickenDay,
    isRunDay,
    targetKcal: Math.round(targetKcal),
    targetProteinG: Math.round(targetProtein),
    totalKcal: Math.round(totalKcal),
    totalProteinG: Math.round(totalProteinG * 10) / 10,
    totalCarbsG: Math.round(totalCarbsG * 10) / 10,
    totalFatG: Math.round(totalFatG * 10) / 10,
    totalCostInr: Math.round(totalCostInr),
    foods,
  };
}

export function computeWeeklyGroceries(
  config: UserConfig,
  pantry: PantryItem[],
  excludedIds?: Set<string>,
): { items: GroceryItem[]; totalWeeklyInr: number; dailyPlans: Record<DayOfWeek, DailyPlan> } {
  const map = new Map<string, GroceryItem>();
  const dailyPlans = {} as Record<DayOfWeek, DailyPlan>;

  for (const day of DAYS_OF_WEEK) {
    const plan = optimizeDailyPlan({ day, config, pantry, excludedIds });
    dailyPlans[day] = plan;
    for (const f of plan.foods) {
      const existing = map.get(f.id);
      if (existing) {
        existing.grams += f.grams;
        existing.costInr = Math.round((existing.costInr + f.costInr) * 10) / 10;
        existing.daysUsed += 1;
      } else {
        map.set(f.id, {
          id: f.id,
          name: f.name,
          grams: f.grams,
          costInr: Math.round(f.costInr * 10) / 10,
          appliance: f.appliance,
          daysUsed: 1,
        });
      }
    }
  }

  const items = Array.from(map.values()).sort((a, b) => b.costInr - a.costInr);
  const totalWeeklyInr = Math.round(items.reduce((sum, item) => sum + item.costInr, 0));
  return { items, totalWeeklyInr, dailyPlans };
}
