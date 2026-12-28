import { useState } from 'react';
import {
  APPLIANCE_LABEL,
  MEAL_SLOT_META,
  type MealSlot,
} from '../data/pantry';
import type { DailyPlan } from '../solver/lpSolver';

interface MealPlanViewProps {
  plan: DailyPlan;
  lockedGrams: Record<string, number>;
  onAdjustGrams: (foodId: string, nextGrams: number) => void;
  onToggleLock: (foodId: string, currentGrams: number) => void;
  onExclude: (foodId: string) => void;
  onLogToday: () => void;
}

const SLOT_ORDER: MealSlot[] = ['breakfast', 'lunch', 'workout', 'dinner'];

export function MealPlanView({
  plan,
  lockedGrams,
  onAdjustGrams,
  onToggleLock,
  onExclude,
  onLogToday,
}: MealPlanViewProps) {
  const [expandedTipId, setExpandedTipId] = useState<string | null>(null);

  return (
    <div>
      <div className="context-row">
        <div className="context-badges">
          <span className={`badge ${plan.isChickenDay ? 'badge-gold' : 'badge-neutral'}`}>
            {plan.isChickenDay ? 'Chicken Rotation Day' : 'Veg + Eggs Rotation Day'}
          </span>
          {plan.isRunDay && (
            <span className="badge badge-blue">10K Training Day (+250 kcal carb refuel)</span>
          )}
          <span className="badge badge-neutral">
            {Object.keys(lockedGrams).length} locked items
          </span>
        </div>
        <button id="btn-log-adherence" className="btn-secondary" onClick={onLogToday}>
          Log Today&apos;s Adherence
        </button>
      </div>

      <div className="meals-grid">
        {SLOT_ORDER.map((slot) => {
          const items = plan.foods.filter((f) => f.mealSlot === slot);
          const slotKcal = Math.round(items.reduce((s, f) => s + f.kcal, 0));
          const slotProt = Math.round(items.reduce((s, f) => s + f.proteinG, 0) * 10) / 10;

          return (
            <section key={slot} className="meal-section" aria-label={MEAL_SLOT_META[slot].label}>
              <div className="meal-header">
                <div>
                  <h2 className="meal-title">{MEAL_SLOT_META[slot].label}</h2>
                  <div className="meal-time">{MEAL_SLOT_META[slot].timeHint}</div>
                </div>
                <div className="meal-subtotals">
                  <div>{slotKcal} kcal</div>
                  <div>{slotProt}g protein</div>
                </div>
              </div>

              {items.length === 0 ? (
                <p className="empty-note">No active items scheduled for this slot.</p>
              ) : (
                <div className="food-list">
                  {items.map((food) => {
                    const isLocked = Object.prototype.hasOwnProperty.call(lockedGrams, food.id);
                    const tipOpen = expandedTipId === food.id;

                    return (
                      <div key={food.id} className="food-row">
                        <div className="food-row-top">
                          <div className="food-name-group">
                            <span className="food-name">{food.name}</span>
                            <span className={`appliance-tag appliance-${food.appliance}`}>
                              {APPLIANCE_LABEL[food.appliance]}
                            </span>
                          </div>

                          <div className="gram-controls">
                            <button
                              type="button"
                              className="btn-ghost"
                              aria-label={`Decrease ${food.name} by 10g`}
                              onClick={() => onAdjustGrams(food.id, Math.max(0, food.grams - 10))}
                            >
                              −10
                            </button>
                            <span className="gram-display">{food.grams}g</span>
                            <button
                              type="button"
                              className="btn-ghost"
                              aria-label={`Increase ${food.name} by 10g`}
                              onClick={() => onAdjustGrams(food.id, food.grams + 10)}
                            >
                              +10
                            </button>
                            <button
                              type="button"
                              className={`btn-ghost ${isLocked ? 'active-lock' : ''}`}
                              title="Lock exact weight and re-optimize remaining foods"
                              onClick={() => onToggleLock(food.id, food.grams)}
                            >
                              {isLocked ? 'Locked' : 'Lock'}
                            </button>
                            <button
                              type="button"
                              className="btn-ghost"
                              title="Skip for today and re-optimize"
                              onClick={() => onExclude(food.id)}
                            >
                              Skip
                            </button>
                          </div>
                        </div>

                        <div className="food-macros">
                          <span>
                            {Math.round(food.kcal)} kcal · P {food.proteinG}g · C {food.carbsG}g · F{' '}
                            {food.fatG}g · ₹{Math.round(food.costInr)}
                          </span>
                          <button
                            type="button"
                            className="btn-ghost"
                            onClick={() => setExpandedTipId(tipOpen ? null : food.id)}
                          >
                            {tipOpen ? 'Hide prep' : 'Prep'}
                          </button>
                        </div>

                        {tipOpen && <div className="food-prep-tip">{food.prepTip}</div>}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
