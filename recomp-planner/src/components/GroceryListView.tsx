import { useState } from 'react';
import { APPLIANCE_LABEL } from '../data/pantry';
import type { GroceryItem } from '../solver/lpSolver';

interface GroceryListViewProps {
  items: GroceryItem[];
  totalWeeklyInr: number;
  onNotify: (msg: string) => void;
}

function formatWeight(grams: number): string {
  if (grams >= 1000) {
    return `${(grams / 1000).toFixed(2)} kg`;
  }
  return `${Math.round(grams)} g`;
}

export function GroceryListView({ items, totalWeeklyInr, onNotify }: GroceryListViewProps) {
  const [checkedIds, setCheckedIds] = useState<Set<string>>(() => new Set());

  const toggleChecked = (id: string) => {
    setCheckedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleCopyMarkdown = async () => {
    const lines = [
      `# Weekly Recomp Grocery List (Est. ₹${totalWeeklyInr})`,
      '',
      ...items.map(
        (item) =>
          `- [ ] **${item.name}** — ${formatWeight(item.grams)} (${item.daysUsed}d, ~₹${Math.round(
            item.costInr,
          )})`,
      ),
    ];
    try {
      await navigator.clipboard.writeText(lines.join('\n'));
      onNotify('Copied weekly Markdown checklist to clipboard');
    } catch {
      onNotify('Clipboard unavailable — select and copy from table');
    }
  };

  return (
    <section className="panel" aria-label="7-Day Aggregated Grocery List">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">7-Day Grocery List</h2>
          <p className="panel-sub">
            Aggregated across Mon–Sun (including Wed/Sun chicken days &amp; run refuel days). Estimated
            budget: <strong className="mono">₹{totalWeeklyInr}</strong> / week.
          </p>
        </div>
        <div className="quick-actions">
          <button
            id="btn-clear-grocery-checks"
            className="btn-secondary"
            onClick={() => setCheckedIds(new Set())}
          >
            Reset Checks
          </button>
          <button id="btn-copy-grocery-md" className="btn-primary" onClick={handleCopyMarkdown}>
            Copy Markdown
          </button>
        </div>
      </div>

      <table className="data-table">
        <thead>
          <tr>
            <th style={{ width: 38 }}>Got</th>
            <th>Ingredient</th>
            <th>Gear</th>
            <th className="num">Days</th>
            <th className="num">Weekly Qty</th>
            <th className="num">Est. Cost</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const done = checkedIds.has(item.id);
            return (
              <tr key={item.id} className={done ? 'checked-row' : ''}>
                <td>
                  <input
                    type="checkbox"
                    checked={done}
                    aria-label={`Mark ${item.name} bought`}
                    onChange={() => toggleChecked(item.id)}
                  />
                </td>
                <td>{item.name}</td>
                <td>
                  <span className={`appliance-tag appliance-${item.appliance}`}>
                    {APPLIANCE_LABEL[item.appliance]}
                  </span>
                </td>
                <td className="num">{item.daysUsed}d</td>
                <td className="num">{formatWeight(item.grams)}</td>
                <td className="num">₹{Math.round(item.costInr)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
