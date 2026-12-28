import { useEffect, useMemo, useState } from 'react';
import { AdherenceLogView } from './components/AdherenceLogView';
import { GroceryListView } from './components/GroceryListView';
import { MacroSummaryBar } from './components/MacroSummaryBar';
import { MealPlanView } from './components/MealPlanView';
import { PantryEditor } from './components/PantryEditor';
import {
  DAYS_OF_WEEK,
  DAY_SHORT_LABEL,
  DEFAULT_CONFIG,
  DEFAULT_PANTRY,
  getTodayDayOfWeek,
  type AdherenceEntry,
  type DayOfWeek,
  type PantryItem,
  type UserConfig,
} from './data/pantry';
import { computeWeeklyGroceries, optimizeDailyPlan } from './solver/lpSolver';

type TabKey = 'plan' | 'groceries' | 'pantry' | 'log';

const STORAGE_KEYS = {
  config: 'recomp_planner_config_v1',
  pantry: 'recomp_planner_pantry_v1',
  log: 'recomp_planner_log_v1',
};

function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export default function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('plan');
  const [selectedDay, setSelectedDay] = useState<DayOfWeek>(() => getTodayDayOfWeek());
  const [config, setConfig] = useState<UserConfig>(() =>
    loadJson(STORAGE_KEYS.config, DEFAULT_CONFIG),
  );
  const [pantry, setPantry] = useState<PantryItem[]>(() =>
    loadJson(STORAGE_KEYS.pantry, DEFAULT_PANTRY),
  );
  const [adherence, setAdherence] = useState<AdherenceEntry[]>(() =>
    loadJson(STORAGE_KEYS.log, []),
  );
  const [lockedGrams, setLockedGrams] = useState<Record<string, number>>({});
  const [excludedIds, setExcludedIds] = useState<Set<string>>(() => new Set());
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEYS.config, JSON.stringify(config));
    } catch {
      /* ignore storage quota errors */
    }
  }, [config]);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEYS.pantry, JSON.stringify(pantry));
    } catch {
      /* ignore */
    }
  }, [pantry]);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEYS.log, JSON.stringify(adherence));
    } catch {
      /* ignore */
    }
  }, [adherence]);

  const notify = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((curr) => (curr === msg ? null : curr)), 2600);
  };

  const dailyPlan = useMemo(
    () =>
      optimizeDailyPlan({
        day: selectedDay,
        config,
        pantry,
        lockedGrams,
        excludedIds,
      }),
    [selectedDay, config, pantry, lockedGrams, excludedIds],
  );

  const weeklyGroceries = useMemo(
    () => computeWeeklyGroceries(config, pantry, excludedIds),
    [config, pantry, excludedIds],
  );

  const handleSelectDay = (day: DayOfWeek) => {
    setSelectedDay(day);
    setLockedGrams({});
    setExcludedIds(new Set());
  };

  const handleAdjustGrams = (foodId: string, nextGrams: number) => {
    setLockedGrams((prev) => ({ ...prev, [foodId]: nextGrams }));
  };

  const handleToggleLock = (foodId: string, currentGrams: number) => {
    setLockedGrams((prev) => {
      const next = { ...prev };
      if (Object.prototype.hasOwnProperty.call(next, foodId)) {
        delete next[foodId];
      } else {
        next[foodId] = currentGrams;
      }
      return next;
    });
  };

  const handleExclude = (foodId: string) => {
    setExcludedIds((prev) => new Set(prev).add(foodId));
    setLockedGrams((prev) => {
      const next = { ...prev };
      delete next[foodId];
      return next;
    });
    notify('Food skipped for today — remaining portions re-optimized');
  };

  const handleResetDayLocks = () => {
    setLockedGrams({});
    setExcludedIds(new Set());
    notify('Re-optimized clean portions for ' + selectedDay);
  };

  const handleQuickLogToday = () => {
    const todayIso = new Date().toISOString().slice(0, 10);
    const entry: AdherenceEntry = {
      date: todayIso,
      day: selectedDay,
      hitCalories: Math.abs(dailyPlan.totalKcal - dailyPlan.targetKcal) <= 60,
      hitProtein: dailyPlan.totalProteinG >= dailyPlan.targetProteinG - 2,
      kcalLogged: dailyPlan.totalKcal,
      proteinLogged: dailyPlan.totalProteinG,
    };
    setAdherence((prev) => [...prev.filter((e) => e.date !== todayIso), entry]);
    notify(`Logged ${dailyPlan.totalKcal} kcal / ${dailyPlan.totalProteinG}g P for ${todayIso}`);
  };

  const handleAddEntry = (entry: AdherenceEntry) => {
    setAdherence((prev) => [...prev.filter((e) => e.date !== entry.date), entry]);
    notify(`Saved check-in for ${entry.date}`);
  };

  const handleDeleteEntry = (date: string) => {
    setAdherence((prev) => prev.filter((e) => e.date !== date));
  };

  const handleExportJson = () => {
    const payload = JSON.stringify({ config, pantry, adherence }, null, 2);
    const blob = new Blob([payload], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `recomp-backup-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    notify('Downloaded offline JSON backup');
  };

  const handleResetDefaults = () => {
    setConfig(DEFAULT_CONFIG);
    setPantry(DEFAULT_PANTRY);
    setLockedGrams({});
    setExcludedIds(new Set());
    notify('Restored default induction & air-fryer pantry');
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand-block">
          <h1>Recomp Planner</h1>
          <p className="brand-subtitle">
            Induction + Air-Fryer macro optimizer · Offline-first PWA
          </p>
        </div>

        <nav className="nav-tabs" aria-label="Primary sections">
          {(
            [
              ['plan', 'Daily Plan'],
              ['groceries', '7-Day Groceries'],
              ['pantry', 'Pantry & Gear'],
              ['log', 'Adherence Log'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              id={`tab-${key}`}
              type="button"
              className={`nav-tab ${activeTab === key ? 'active' : ''}`}
              onClick={() => setActiveTab(key)}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main>
        <div className="control-strip">
          <div className="day-selector" role="group" aria-label="Select day of week">
            {DAYS_OF_WEEK.map((day) => {
              const isChicken = config.chickenDays.includes(day);
              const isRun = config.runDays.includes(day);
              return (
                <button
                  key={day}
                  id={`day-${day}`}
                  type="button"
                  className={`day-btn ${selectedDay === day ? 'active' : ''}`}
                  onClick={() => handleSelectDay(day)}
                  title={`${DAY_SHORT_LABEL[day]}${isChicken ? ' · Chicken Day' : ''}${
                    isRun ? ' · Run Day' : ''
                  }`}
                >
                  <span className="day-btn-name">{DAY_SHORT_LABEL[day]}</span>
                  <span className="day-btn-tags">
                    {isChicken && <span className="dot-chicken" />}
                    {isRun && <span className="dot-run" />}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="quick-actions">
            <label className="target-pill">
              <span>kcal</span>
              <input
                id="input-target-kcal"
                type="number"
                min={1400}
                max={3400}
                step={25}
                value={config.targetKcal}
                onChange={(e) =>
                  setConfig((prev) => ({
                    ...prev,
                    targetKcal: Math.max(1200, Number(e.target.value) || 1957),
                  }))
                }
              />
            </label>
            <label className="target-pill">
              <span>Protein</span>
              <input
                id="input-target-protein"
                type="number"
                min={60}
                max={200}
                step={5}
                value={config.targetProteinG}
                onChange={(e) =>
                  setConfig((prev) => ({
                    ...prev,
                    targetProteinG: Math.max(50, Number(e.target.value) || 100),
                  }))
                }
              />
              <span>g</span>
            </label>
            <button
              id="btn-reoptimize"
              type="button"
              className="btn-primary"
              onClick={handleResetDayLocks}
            >
              Re-Optimize
            </button>
          </div>
        </div>

        <MacroSummaryBar plan={dailyPlan} />

        {activeTab === 'plan' && (
          <MealPlanView
            plan={dailyPlan}
            lockedGrams={lockedGrams}
            onAdjustGrams={handleAdjustGrams}
            onToggleLock={handleToggleLock}
            onExclude={handleExclude}
            onLogToday={handleQuickLogToday}
          />
        )}

        {activeTab === 'groceries' && (
          <GroceryListView
            items={weeklyGroceries.items}
            totalWeeklyInr={weeklyGroceries.totalWeeklyInr}
            onNotify={notify}
          />
        )}

        {activeTab === 'pantry' && (
          <PantryEditor
            config={config}
            pantry={pantry}
            onUpdateConfig={setConfig}
            onUpdatePantry={setPantry}
            onResetDefaults={handleResetDefaults}
          />
        )}

        {activeTab === 'log' && (
          <AdherenceLogView
            entries={adherence}
            currentPlan={dailyPlan}
            onAddEntry={handleAddEntry}
            onDeleteEntry={handleDeleteEntry}
            onExportJson={handleExportJson}
          />
        )}
      </main>

      {toast && (
        <div className="toast" role="status" aria-live="polite">
          {toast}
        </div>
      )}
    </div>
  );
}
