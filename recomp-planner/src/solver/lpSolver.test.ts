import { describe, expect, it } from 'vitest';
import { DEFAULT_CONFIG, DEFAULT_PANTRY } from '../data/pantry';
import { computeWeeklyGroceries, optimizeDailyPlan } from './lpSolver';

describe('recomp-planner offline macro optimizer', () => {
  it('hits ~1957 kcal and >=100g protein on non-chicken days with 0g chicken', () => {
    const plan = optimizeDailyPlan({
      day: 'monday',
      config: DEFAULT_CONFIG,
      pantry: DEFAULT_PANTRY,
    });
    expect(plan.isChickenDay).toBe(false);
    expect(plan.foods.some((f) => f.id === 'chicken_breast')).toBe(false);
    expect(Math.abs(plan.totalKcal - 1957)).toBeLessThanOrEqual(45);
    expect(plan.totalProteinG).toBeGreaterThanOrEqual(99);
  });

  it('schedules air-fried chicken breast on Wednesdays and Sundays', () => {
    for (const day of ['wednesday', 'sunday'] as const) {
      const plan = optimizeDailyPlan({
        day,
        config: DEFAULT_CONFIG,
        pantry: DEFAULT_PANTRY,
      });
      expect(plan.isChickenDay).toBe(true);
      const chicken = plan.foods.find((f) => f.id === 'chicken_breast');
      expect(chicken).toBeDefined();
      expect(chicken!.grams).toBeGreaterThanOrEqual(150);
      expect(Math.abs(plan.totalKcal - plan.targetKcal)).toBeLessThanOrEqual(45);
      expect(plan.totalProteinG).toBeGreaterThanOrEqual(99);
    }
  });

  it('adds +250 kcal carb refuel on 10K run days', () => {
    const restDay = optimizeDailyPlan({
      day: 'monday',
      config: DEFAULT_CONFIG,
      pantry: DEFAULT_PANTRY,
    });
    const runDay = optimizeDailyPlan({
      day: 'tuesday',
      config: DEFAULT_CONFIG,
      pantry: DEFAULT_PANTRY,
    });
    expect(runDay.isRunDay).toBe(true);
    expect(runDay.targetKcal).toBe(restDay.targetKcal + 250);
    expect(runDay.totalKcal).toBeGreaterThan(restDay.totalKcal + 180);
  });

  it('respects appliance filter (induction + no-cook only)', () => {
    const plan = optimizeDailyPlan({
      day: 'wednesday',
      config: { ...DEFAULT_CONFIG, allowedAppliances: ['induction', 'no_cook'] },
      pantry: DEFAULT_PANTRY,
    });
    expect(plan.foods.every((f) => f.appliance !== 'air_fryer')).toBe(true);
    expect(plan.totalProteinG).toBeGreaterThanOrEqual(95);
  });

  it('honors locked gram overrides and excluded items', () => {
    const plan = optimizeDailyPlan({
      day: 'friday',
      config: DEFAULT_CONFIG,
      pantry: DEFAULT_PANTRY,
      lockedGrams: { soya_chunks: 65 },
      excludedIds: new Set(['peanut_butter']),
    });
    const soya = plan.foods.find((f) => f.id === 'soya_chunks');
    expect(soya?.grams).toBe(65);
    expect(soya?.locked).toBe(true);
    expect(plan.foods.some((f) => f.id === 'peanut_butter')).toBe(false);
  });

  it('aggregates 7-day groceries with realistic chicken total across Wed+Sun', () => {
    const { items, totalWeeklyInr } = computeWeeklyGroceries(DEFAULT_CONFIG, DEFAULT_PANTRY);
    const chicken = items.find((i) => i.id === 'chicken_breast');
    expect(chicken).toBeDefined();
    expect(chicken!.daysUsed).toBe(2);
    expect(chicken!.grams).toBeGreaterThanOrEqual(300);
    expect(totalWeeklyInr).toBeGreaterThan(800);
    expect(totalWeeklyInr).toBeLessThan(3500);
  });
});
