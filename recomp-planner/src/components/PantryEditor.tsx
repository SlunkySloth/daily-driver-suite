import { useState, type FormEvent } from 'react';
import {
  APPLIANCE_LABEL,
  DAYS_OF_WEEK,
  DAY_SHORT_LABEL,
  type Appliance,
  type DayOfWeek,
  type MealSlot,
  type PantryItem,
  type UserConfig,
} from '../data/pantry';

interface PantryEditorProps {
  config: UserConfig;
  pantry: PantryItem[];
  onUpdateConfig: (next: UserConfig) => void;
  onUpdatePantry: (next: PantryItem[]) => void;
  onResetDefaults: () => void;
}

const APPLIANCES: Appliance[] = ['induction', 'air_fryer', 'no_cook'];

export function PantryEditor({
  config,
  pantry,
  onUpdateConfig,
  onUpdatePantry,
  onResetDefaults,
}: PantryEditorProps) {
  const [newName, setNewName] = useState('');
  const [newKcal, setNewKcal] = useState('150');
  const [newProt, setNewProt] = useState('12');
  const [newCarbs, setNewCarbs] = useState('15');
  const [newFat, setNewFat] = useState('4');
  const [newCost, setNewCost] = useState('20');
  const [newAppliance, setNewAppliance] = useState<Appliance>('induction');
  const [newSlot, setNewSlot] = useState<MealSlot>('dinner');

  const toggleDayIn = (field: 'chickenDays' | 'runDays', day: DayOfWeek) => {
    const list = config[field];
    const next = list.includes(day) ? list.filter((d) => d !== day) : [...list, day];
    onUpdateConfig({ ...config, [field]: next });
  };

  const toggleAppliance = (app: Appliance) => {
    const exists = config.allowedAppliances.includes(app);
    if (exists && config.allowedAppliances.length === 1) return;
    const next = exists
      ? config.allowedAppliances.filter((a) => a !== app)
      : [...config.allowedAppliances, app];
    onUpdateConfig({ ...config, allowedAppliances: next });
  };

  const updateItemField = <K extends keyof PantryItem>(id: string, key: K, value: PantryItem[K]) => {
    onUpdatePantry(pantry.map((item) => (item.id === id ? { ...item, [key]: value } : item)));
  };

  const handleAddFood = (e: FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    const custom: PantryItem = {
      id: `custom_${Date.now()}`,
      name: newName.trim(),
      kcalPer100g: Math.max(0, Number(newKcal) || 0),
      proteinPer100g: Math.max(0, Number(newProt) || 0),
      carbsPer100g: Math.max(0, Number(newCarbs) || 0),
      fatPer100g: Math.max(0, Number(newFat) || 0),
      costInrPer100g: Math.max(0, Number(newCost) || 0),
      appliance: newAppliance,
      mealSlot: newSlot,
      prepTip: 'Custom pantry addition.',
      minG: 0,
      maxG: 200,
      idealG: 80,
      enabled: true,
    };
    onUpdatePantry([...pantry, custom]);
    setNewName('');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Kitchen Gear &amp; Weekly Rotation</h2>
            <p className="panel-sub">
              Constraints feed directly into the offline convex macro optimizer.
            </p>
          </div>
          <button id="btn-reset-defaults" className="btn-secondary" onClick={onResetDefaults}>
            Restore Defaults
          </button>
        </div>

        <div style={{ display: 'grid', gap: 14 }}>
          <div>
            <div className="macro-label" style={{ marginBottom: 8 }}>
              Available Appliances
            </div>
            <div className="chip-row">
              {APPLIANCES.map((app) => (
                <button
                  key={app}
                  type="button"
                  className={`toggle-chip ${config.allowedAppliances.includes(app) ? 'active-blue' : ''}`}
                  onClick={() => toggleAppliance(app)}
                >
                  {APPLIANCE_LABEL[app]}
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="macro-label" style={{ marginBottom: 8 }}>
              Chicken Rotation Days (Default: Wed &amp; Sun)
            </div>
            <div className="chip-row">
              {DAYS_OF_WEEK.map((day) => (
                <button
                  key={day}
                  type="button"
                  className={`toggle-chip ${config.chickenDays.includes(day) ? 'active-gold' : ''}`}
                  onClick={() => toggleDayIn('chickenDays', day)}
                >
                  {DAY_SHORT_LABEL[day]}
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="macro-label" style={{ marginBottom: 8 }}>
              10K Running Days (+{config.runDayBonusKcal} kcal Carb Refuel)
            </div>
            <div className="chip-row">
              {DAYS_OF_WEEK.map((day) => (
                <button
                  key={day}
                  type="button"
                  className={`toggle-chip ${config.runDays.includes(day) ? 'active-blue' : ''}`}
                  onClick={() => toggleDayIn('runDays', day)}
                >
                  {DAY_SHORT_LABEL[day]}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Pantry Inventory &amp; INR Prices</h2>
            <p className="panel-sub">
              Toggle items on/off or adjust per-100g prices to match local stores.
            </p>
          </div>
        </div>

        <table className="data-table">
          <thead>
            <tr>
              <th>Use</th>
              <th>Item</th>
              <th>Gear</th>
              <th className="num">kcal/100g</th>
              <th className="num">P/100g</th>
              <th className="num">Max g</th>
              <th className="num">₹ / 100g</th>
            </tr>
          </thead>
          <tbody>
            {pantry.map((item) => (
              <tr key={item.id}>
                <td>
                  <input
                    type="checkbox"
                    checked={item.enabled}
                    aria-label={`Enable ${item.name}`}
                    onChange={(e) => updateItemField(item.id, 'enabled', e.target.checked)}
                  />
                </td>
                <td>{item.name}</td>
                <td>
                  <span className={`appliance-tag appliance-${item.appliance}`}>
                    {APPLIANCE_LABEL[item.appliance]}
                  </span>
                </td>
                <td className="num">{item.kcalPer100g}</td>
                <td className="num">{item.proteinPer100g}g</td>
                <td className="num">
                  <input
                    type="number"
                    min={0}
                    max={600}
                    step={10}
                    value={item.maxG}
                    style={{
                      width: 64,
                      background: 'var(--bg-canvas)',
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 5,
                      padding: '3px 6px',
                      textAlign: 'right',
                    }}
                    onChange={(e) => updateItemField(item.id, 'maxG', Number(e.target.value) || 0)}
                  />
                </td>
                <td className="num">
                  <input
                    type="number"
                    min={0}
                    step={0.5}
                    value={item.costInrPer100g}
                    style={{
                      width: 64,
                      background: 'var(--bg-canvas)',
                      border: '1px solid var(--border-hairline)',
                      borderRadius: 5,
                      padding: '3px 6px',
                      textAlign: 'right',
                    }}
                    onChange={(e) =>
                      updateItemField(item.id, 'costInrPer100g', Number(e.target.value) || 0)
                    }
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <form onSubmit={handleAddFood} style={{ marginTop: 20 }}>
          <div className="macro-label">Add Custom Staple (per 100g)</div>
          <div className="form-grid">
            <div className="field-group">
              <label htmlFor="custom-name">Name</label>
              <input
                id="custom-name"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="e.g. Whey Scoop"
              />
            </div>
            <div className="field-group">
              <label htmlFor="custom-kcal">kcal</label>
              <input id="custom-kcal" type="number" value={newKcal} onChange={(e) => setNewKcal(e.target.value)} />
            </div>
            <div className="field-group">
              <label htmlFor="custom-prot">Protein (g)</label>
              <input id="custom-prot" type="number" value={newProt} onChange={(e) => setNewProt(e.target.value)} />
            </div>
            <div className="field-group">
              <label htmlFor="custom-carbs">Carbs (g)</label>
              <input id="custom-carbs" type="number" value={newCarbs} onChange={(e) => setNewCarbs(e.target.value)} />
            </div>
            <div className="field-group">
              <label htmlFor="custom-fat">Fat (g)</label>
              <input id="custom-fat" type="number" value={newFat} onChange={(e) => setNewFat(e.target.value)} />
            </div>
            <div className="field-group">
              <label htmlFor="custom-cost">Cost (₹)</label>
              <input id="custom-cost" type="number" value={newCost} onChange={(e) => setNewCost(e.target.value)} />
            </div>
            <div className="field-group">
              <label htmlFor="custom-gear">Gear</label>
              <select
                id="custom-gear"
                value={newAppliance}
                onChange={(e) => setNewAppliance(e.target.value as Appliance)}
              >
                <option value="induction">Induction</option>
                <option value="air_fryer">Air Fryer</option>
                <option value="no_cook">No-Cook</option>
              </select>
            </div>
            <div className="field-group">
              <label htmlFor="custom-slot">Meal Slot</label>
              <select
                id="custom-slot"
                value={newSlot}
                onChange={(e) => setNewSlot(e.target.value as MealSlot)}
              >
                <option value="breakfast">Breakfast</option>
                <option value="lunch">Lunch</option>
                <option value="workout">Pre / Post-Run</option>
                <option value="dinner">Dinner</option>
              </select>
            </div>
          </div>
          <div style={{ marginTop: 12 }}>
            <button id="btn-add-custom-food" type="submit" className="btn-primary">
              Add to Pantry
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
