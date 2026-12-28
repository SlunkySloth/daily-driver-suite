import { useState, type FormEvent } from 'react';
import { getTodayDayOfWeek, type AdherenceEntry } from '../data/pantry';
import type { DailyPlan } from '../solver/lpSolver';

interface AdherenceLogViewProps {
  entries: AdherenceEntry[];
  currentPlan: DailyPlan;
  onAddEntry: (entry: AdherenceEntry) => void;
  onDeleteEntry: (date: string) => void;
  onExportJson: () => void;
}

export function AdherenceLogView({
  entries,
  currentPlan,
  onAddEntry,
  onDeleteEntry,
  onExportJson,
}: AdherenceLogViewProps) {
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [bodyweight, setBodyweight] = useState('');
  const [runKm, setRunKm] = useState(currentPlan.isRunDay ? '5.0' : '0');
  const [hitCalories, setHitCalories] = useState(true);
  const [hitProtein, setHitProtein] = useState(true);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const parsedBw = bodyweight.trim() ? Number(bodyweight) : undefined;
    const parsedRun = runKm.trim() ? Number(runKm) : undefined;
    onAddEntry({
      date,
      day: getTodayDayOfWeek(),
      hitCalories,
      hitProtein,
      bodyweightKg: parsedBw && !Number.isNaN(parsedBw) ? parsedBw : undefined,
      runKm: parsedRun && !Number.isNaN(parsedRun) && parsedRun > 0 ? parsedRun : undefined,
      kcalLogged: currentPlan.totalKcal,
      proteinLogged: currentPlan.totalProteinG,
    });
  };

  const sorted = [...entries].sort((a, b) => a.date.localeCompare(b.date));
  const bwPoints = sorted.filter((e) => typeof e.bodyweightKg === 'number');
  const proteinHits = entries.filter((e) => e.hitProtein).length;
  const totalKm = Math.round(entries.reduce((s, e) => s + (e.runKm ?? 0), 0) * 10) / 10;

  // Build crisp SVG polyline for bodyweight trend
  const svgW = 420;
  const svgH = 140;
  const pad = 22;
  let polyPoints = '';
  let minBw = 65;
  let maxBw = 75;
  if (bwPoints.length >= 2) {
    const vals = bwPoints.map((p) => p.bodyweightKg!);
    minBw = Math.floor(Math.min(...vals) - 1);
    maxBw = Math.ceil(Math.max(...vals) + 1);
    const span = Math.max(1, maxBw - minBw);
    polyPoints = bwPoints
      .map((p, idx) => {
        const x = pad + (idx / (bwPoints.length - 1)) * (svgW - pad * 2);
        const y = svgH - pad - ((p.bodyweightKg! - minBw) / span) * (svgH - pad * 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');
  }

  return (
    <div className="adherence-grid">
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Log Recomp Check-In</h2>
            <p className="panel-sub">Stored locally in your browser — 100% offline.</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 12 }}>
          <div className="field-group">
            <label htmlFor="log-date">Date</label>
            <input id="log-date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </div>
          <div className="form-grid" style={{ marginTop: 0 }}>
            <div className="field-group">
              <label htmlFor="log-bw">Morning Weight (kg)</label>
              <input
                id="log-bw"
                type="number"
                step="0.1"
                placeholder="e.g. 72.4"
                value={bodyweight}
                onChange={(e) => setBodyweight(e.target.value)}
              />
            </div>
            <div className="field-group">
              <label htmlFor="log-run">Run Distance (km)</label>
              <input
                id="log-run"
                type="number"
                step="0.5"
                min="0"
                value={runKm}
                onChange={(e) => setRunKm(e.target.value)}
              />
            </div>
          </div>

          <div className="chip-row">
            <button
              type="button"
              className={`toggle-chip ${hitCalories ? 'active-blue' : ''}`}
              onClick={() => setHitCalories((v) => !v)}
            >
              {hitCalories ? '✓' : '○'} Hit {currentPlan.targetKcal} kcal
            </button>
            <button
              type="button"
              className={`toggle-chip ${hitProtein ? 'active-gold' : ''}`}
              onClick={() => setHitProtein((v) => !v)}
            >
              {hitProtein ? '✓' : '○'} Hit {currentPlan.targetProteinG}g Protein
            </button>
          </div>

          <button id="btn-save-checkin" type="submit" className="btn-primary">
            Save Daily Check-In
          </button>
        </form>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Trend &amp; History</h2>
            <p className="panel-sub">
              Protein hit rate:{' '}
              <strong className="mono">
                {entries.length ? `${Math.round((proteinHits / entries.length) * 100)}%` : '—'}
              </strong>{' '}
              · Logged running volume: <strong className="mono">{totalKm} km</strong>
            </p>
          </div>
          <button id="btn-export-log-json" className="btn-secondary" onClick={onExportJson}>
            Export JSON
          </button>
        </div>

        {bwPoints.length >= 2 ? (
          <div className="chart-wrap">
            <svg viewBox={`0 0 ${svgW} ${svgH}`} style={{ width: '100%', height: 140 }}>
              <line
                x1={pad}
                y1={svgH - pad}
                x2={svgW - pad}
                y2={svgH - pad}
                stroke="#1e2b42"
                strokeWidth="1"
              />
              <polyline
                fill="none"
                stroke="#38bdf8"
                strokeWidth="2.5"
                strokeLinejoin="round"
                points={polyPoints}
              />
              {bwPoints.map((p, idx) => {
                const span = Math.max(1, maxBw - minBw);
                const x = pad + (idx / (bwPoints.length - 1)) * (svgW - pad * 2);
                const y = svgH - pad - ((p.bodyweightKg! - minBw) / span) * (svgH - pad * 2);
                return <circle key={p.date} cx={x} cy={y} r="3.5" fill="#e5b84b" />;
              })}
              <text x={pad} y={14} fill="#687893" fontSize="10" fontFamily="JetBrains Mono">
                {maxBw} kg
              </text>
              <text x={pad} y={svgH - 6} fill="#687893" fontSize="10" fontFamily="JetBrains Mono">
                {minBw} kg
              </text>
            </svg>
          </div>
        ) : (
          <p className="empty-note">Log at least 2 bodyweight check-ins to render the trendline.</p>
        )}

        {sorted.length > 0 && (
          <table className="data-table" style={{ marginTop: 12 }}>
            <thead>
              <tr>
                <th>Date</th>
                <th className="num">Macros</th>
                <th className="num">Weight</th>
                <th className="num">Run</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {[...sorted].reverse().map((entry) => (
                <tr key={entry.date}>
                  <td className="mono">{entry.date}</td>
                  <td className="num">
                    {entry.kcalLogged} / {entry.proteinLogged}g
                  </td>
                  <td className="num">{entry.bodyweightKg ? `${entry.bodyweightKg} kg` : '—'}</td>
                  <td className="num">{entry.runKm ? `${entry.runKm} km` : '—'}</td>
                  <td className="num">
                    <button
                      type="button"
                      className="btn-ghost"
                      onClick={() => onDeleteEntry(entry.date)}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
