import type { DailyPlan } from '../solver/lpSolver';

interface MacroSummaryBarProps {
  plan: DailyPlan;
}

export function MacroSummaryBar({ plan }: MacroSummaryBarProps) {
  const kcalDelta = plan.totalKcal - plan.targetKcal;
  const kcalOk = Math.abs(kcalDelta) <= 40;
  const kcalPct = Math.min(100, (plan.totalKcal / Math.max(1, plan.targetKcal)) * 100);

  const protDelta = Math.round((plan.totalProteinG - plan.targetProteinG) * 10) / 10;
  const protOk = plan.totalProteinG >= plan.targetProteinG - 2;
  const protPct = Math.min(100, (plan.totalProteinG / Math.max(1, plan.targetProteinG)) * 100);

  const carbTarget = Math.max(100, Math.round((plan.targetKcal - plan.targetProteinG * 4 - 55 * 9) / 4));
  const carbPct = Math.min(100, (plan.totalCarbsG / carbTarget) * 100);

  const fatPct = Math.min(100, (plan.totalFatG / 65) * 100);

  return (
    <section className="macro-strip" aria-label="Daily Macro Totals">
      <div className="macro-tile">
        <div className="macro-tile-head">
          <span className="macro-label">Calories</span>
          <span className={`macro-delta ${kcalOk ? 'ok' : 'warn'}`}>
            {kcalDelta >= 0 ? `+${kcalDelta}` : kcalDelta} kcal
          </span>
        </div>
        <div className="macro-value">
          {plan.totalKcal}
          <span className="macro-unit">/ {plan.targetKcal}</span>
        </div>
        <div className="bar-track">
          <div className="bar-fill blue" style={{ width: `${kcalPct}%` }} />
        </div>
      </div>

      <div className="macro-tile">
        <div className="macro-tile-head">
          <span className="macro-label">Protein</span>
          <span className={`macro-delta ${protOk ? 'ok' : 'warn'}`}>
            {protDelta >= 0 ? `+${protDelta}g` : `${protDelta}g`}
          </span>
        </div>
        <div className="macro-value">
          {plan.totalProteinG.toFixed(1)}
          <span className="macro-unit">/ {plan.targetProteinG}g</span>
        </div>
        <div className="bar-track">
          <div className="bar-fill gold" style={{ width: `${protPct}%` }} />
        </div>
      </div>

      <div className="macro-tile">
        <div className="macro-tile-head">
          <span className="macro-label">Carbs</span>
          <span className="macro-delta ok">{Math.round((plan.totalCarbsG * 4 * 100) / Math.max(1, plan.totalKcal))}%</span>
        </div>
        <div className="macro-value">
          {plan.totalCarbsG.toFixed(0)}
          <span className="macro-unit">g</span>
        </div>
        <div className="bar-track">
          <div className="bar-fill blue" style={{ width: `${carbPct}%` }} />
        </div>
      </div>

      <div className="macro-tile">
        <div className="macro-tile-head">
          <span className="macro-label">Fats</span>
          <span className={`macro-delta ${plan.totalFatG >= 40 && plan.totalFatG <= 70 ? 'ok' : 'warn'}`}>
            {plan.totalFatG <= 68 ? 'In range' : 'High'}
          </span>
        </div>
        <div className="macro-value">
          {plan.totalFatG.toFixed(1)}
          <span className="macro-unit">g</span>
        </div>
        <div className="bar-track">
          <div className="bar-fill muted" style={{ width: `${fatPct}%` }} />
        </div>
      </div>

      <div className="macro-tile">
        <div className="macro-tile-head">
          <span className="macro-label">Est. Cost</span>
          <span className="macro-delta ok">~₹{Math.round(plan.totalCostInr * 7)}/wk</span>
        </div>
        <div className="macro-value">
          ₹{plan.totalCostInr}
          <span className="macro-unit">/ day</span>
        </div>
        <div className="bar-track">
          <div
            className="bar-fill gold"
            style={{ width: `${Math.min(100, (plan.totalCostInr / 320) * 100)}%` }}
          />
        </div>
      </div>
    </section>
  );
}
