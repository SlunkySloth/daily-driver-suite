import { useEffect, useState } from 'react';
import { KIND_LABEL, type StudyUnit } from '../types';

interface UnitReaderProps {
  unit: StudyUnit;
  isCompleted: boolean;
  onBack: () => void;
  onToggleComplete: (unitId: string) => void;
  onNotify: (msg: string) => void;
}

export function UnitReader({
  unit,
  isCompleted,
  onBack,
  onToggleComplete,
  onNotify,
}: UnitReaderProps) {
  const [scrollPct, setScrollPct] = useState(0);
  const [codeLang, setCodeLang] = useState<'python' | 'cpp'>('python');
  const [revealed, setRevealed] = useState<Record<number, boolean>>({});

  useEffect(() => {
    window.scrollTo({ top: 0 });
    const onScroll = () => {
      const doc = document.documentElement;
      const maxScroll = Math.max(1, doc.scrollHeight - doc.clientHeight);
      setScrollPct(Math.min(100, Math.round((doc.scrollTop / maxScroll) * 100)));
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, [unit.id]);

  const hasCode = Boolean(unit.python_code || unit.cpp_code);
  const activeCode =
    codeLang === 'python'
      ? unit.python_code || unit.cpp_code
      : unit.cpp_code || unit.python_code;

  const handleCopyCode = async () => {
    if (!activeCode) return;
    try {
      await navigator.clipboard.writeText(activeCode);
      onNotify(`Copied ${codeLang === 'python' ? 'Python 3' : 'C++17'} template`);
    } catch {
      onNotify('Select code block to copy');
    }
  };

  return (
    <div className="reader-shell">
      <header className="reader-topbar">
        <div className="reader-topbar-row">
          <button type="button" className="btn-secondary" onClick={onBack}>
            ← Back
          </button>
          <span className="time-pill">
            ~{unit.estimated_minutes}m · {scrollPct}%
          </span>
          <button
            type="button"
            className={isCompleted ? 'btn-done' : 'btn-primary'}
            onClick={() => onToggleComplete(unit.id)}
          >
            {isCompleted ? 'Completed ✓' : 'Mark Done'}
          </button>
        </div>
        <div className="progress-rail">
          <div className="progress-fill" style={{ width: `${scrollPct}%` }} />
        </div>
      </header>

      <article className="reader-body">
        <span className={`kind-badge kind-${unit.kind}`}>{KIND_LABEL[unit.kind]}</span>
        <h1 className="reader-title">{unit.title}</h1>
        <div className="unit-source">{unit.source_book}</div>

        <section className="reader-block">
          <h2>Core Intuition</h2>
          <p>{unit.intuition}</p>
        </section>

        {(unit.invariant || unit.complexity) && (
          <section className="reader-block gold-block">
            <h2>Invariant &amp; Complexity</h2>
            {unit.invariant && (
              <p>
                <strong>Invariant:</strong> {unit.invariant}
              </p>
            )}
            {unit.complexity && (
              <p style={{ fontFamily: 'var(--mono)', fontSize: '0.84rem', color: 'var(--gold)' }}>
                {unit.complexity}
              </p>
            )}
          </section>
        )}

        {unit.core_concepts.length > 0 && (
          <section className="reader-block">
            <h2>Key Concepts &amp; Mental Models</h2>
            <ul className="reader-list">
              {unit.core_concepts.map((c, idx) => (
                <li key={idx}>{c}</li>
              ))}
            </ul>
          </section>
        )}

        {unit.ascii_diagram && (
          <section className="reader-block">
            <h2>Visual Diagram</h2>
            <pre className="ascii-box">{unit.ascii_diagram}</pre>
          </section>
        )}

        {unit.worked_example && (
          <section className="reader-block">
            <h2>Worked Dry-Run</h2>
            <p style={{ whiteSpace: 'pre-line' }}>{unit.worked_example}</p>
          </section>
        )}

        {hasCode && (
          <section className="reader-block">
            <div className="code-tabs">
              <div className="code-tab-btns">
                {unit.python_code && (
                  <button
                    type="button"
                    className={`chip ${codeLang === 'python' ? 'active' : ''}`}
                    onClick={() => setCodeLang('python')}
                  >
                    Python 3
                  </button>
                )}
                {unit.cpp_code && (
                  <button
                    type="button"
                    className={`chip ${codeLang === 'cpp' ? 'active' : ''}`}
                    onClick={() => setCodeLang('cpp')}
                  >
                    C++17
                  </button>
                )}
              </div>
              <button type="button" className="btn-secondary" onClick={handleCopyCode}>
                Copy
              </button>
            </div>
            <pre className="code-box">{activeCode}</pre>
          </section>
        )}

        {unit.raw_text && (
          <section className="reader-block">
            <h2>Chapter Text</h2>
            <div className="raw-chapter">{unit.raw_text}</div>
          </section>
        )}

        {unit.common_pitfalls.length > 0 && (
          <section className="reader-block gold-block">
            <h2>Interview Traps &amp; Common Pitfalls</h2>
            <ul className="reader-list">
              {unit.common_pitfalls.map((p, idx) => (
                <li key={idx}>{p}</li>
              ))}
            </ul>
          </section>
        )}

        {unit.practice_problems.length > 0 && (
          <section className="reader-block">
            <h2>Curated Practice Problems</h2>
            <ul className="reader-list">
              {unit.practice_problems.map((prob, idx) => (
                <li key={idx}>{prob}</li>
              ))}
            </ul>
          </section>
        )}

        {unit.active_recall.length > 0 && (
          <section className="reader-block">
            <h2>Active Recall Self-Check</h2>
            {unit.active_recall.map((qa, idx) => {
              const isOpen = Boolean(revealed[idx]);
              return (
                <div key={idx} className="qa-item">
                  <div className="qa-q">
                    Q{idx + 1}. {qa.question}
                  </div>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setRevealed((prev) => ({ ...prev, [idx]: !prev[idx] }))}
                  >
                    {isOpen ? 'Hide Answer' : 'Reveal Answer'}
                  </button>
                  {isOpen && <div className="qa-a">{qa.answer}</div>}
                </div>
              );
            })}
          </section>
        )}

        <div style={{ marginTop: 20, display: 'flex', justifyContent: 'space-between', gap: 10 }}>
          <button type="button" className="btn-secondary" onClick={onBack}>
            ← Back to Pack
          </button>
          <button
            type="button"
            className={isCompleted ? 'btn-done' : 'btn-primary'}
            onClick={() => onToggleComplete(unit.id)}
          >
            {isCompleted ? 'Completed ✓' : 'Finish & Log Study ✓'}
          </button>
        </div>
      </article>
    </div>
  );
}
