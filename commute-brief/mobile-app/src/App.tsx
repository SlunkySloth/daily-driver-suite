import { useEffect, useMemo, useState } from 'react';
import { BookImporter } from './components/BookImporter';
import { FlashcardQuiz } from './components/FlashcardQuiz';
import { UnitReader } from './components/UnitReader';
import curriculumData from './data/curriculum.json';
import {
  DEFAULT_STUDY_STATE,
  composeCommutePack,
  getFlashcardDeck,
  rateFlashcard,
  toggleUnitCompleted,
} from './logic/studyEngine';
import { KIND_LABEL, type StudyState, type StudyUnit, type UnitKind } from './types';

type Tab = 'today' | 'library' | 'quiz' | 'books';
type FilterKind = 'all' | UnitKind | 'imported';

const STATE_KEY = 'commute_brief_sde_state_v1';
const USER_BOOKS_KEY = 'commute_brief_sde_user_books_v1';

const BUILTIN_UNITS = curriculumData as StudyUnit[];

function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export default function App() {
  const [tab, setTab] = useState<Tab>('today');
  const [studyState, setStudyState] = useState<StudyState>(() =>
    loadJson(STATE_KEY, DEFAULT_STUDY_STATE),
  );
  const [userUnits, setUserUnits] = useState<StudyUnit[]>(() => loadJson(USER_BOOKS_KEY, []));
  const [activeUnitId, setActiveUnitId] = useState<string | null>(null);
  const [filterKind, setFilterKind] = useState<FilterKind>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [quizStudiedOnly, setQuizStudiedOnly] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(STATE_KEY, JSON.stringify(studyState));
    } catch {
      /* ignore storage errors */
    }
  }, [studyState]);

  useEffect(() => {
    try {
      localStorage.setItem(USER_BOOKS_KEY, JSON.stringify(userUnits));
    } catch {
      /* ignore storage errors */
    }
  }, [userUnits]);

  const notify = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((curr) => (curr === msg ? null : curr)), 2400);
  };

  const catalog = useMemo(() => [...userUnits, ...BUILTIN_UNITS], [userUnits]);

  const activeUnit = useMemo(
    () => (activeUnitId ? catalog.find((u) => u.id === activeUnitId) ?? null : null),
    [activeUnitId, catalog],
  );

  const todayPack = useMemo(() => composeCommutePack(catalog, studyState), [catalog, studyState]);

  const filteredCatalog = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return catalog.filter((u) => {
      if (filterKind === 'imported' && !u.is_user_ingested) return false;
      if (filterKind !== 'all' && filterKind !== 'imported' && u.kind !== filterKind) return false;
      if (!q) return true;
      return (
        u.title.toLowerCase().includes(q) ||
        u.source_book.toLowerCase().includes(q) ||
        u.intuition.toLowerCase().includes(q) ||
        u.tags.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [catalog, filterKind, searchQuery]);

  const flashcardDeck = useMemo(
    () => getFlashcardDeck(catalog, studyState, quizStudiedOnly),
    [catalog, studyState, quizStudiedOnly],
  );

  const completedCount = Object.keys(studyState.completed).length;

  const handleToggleComplete = (unitId: string) => {
    const wasDone = Boolean(studyState.completed[unitId]);
    setStudyState((prev) => toggleUnitCompleted(prev, unitId));
    notify(wasDone ? 'Marked as unread' : 'Logged completion & unlocked recall cards');
  };

  const handleRotatePack = () => {
    setStudyState((prev) => ({ ...prev, packOffset: prev.packOffset + 1 }));
    notify('Loaded next 40-minute commute pack');
  };

  const handleImportUnits = (chunks: StudyUnit[]) => {
    setUserUnits((prev) => [...chunks, ...prev]);
    notify(`Queued ${chunks.length} commute chunk(s) into Today`);
    setTab('today');
  };

  const handleDeleteUserUnit = (unitId: string) => {
    setUserUnits((prev) => prev.filter((u) => u.id !== unitId));
    notify('Removed imported chapter');
  };

  const handleRateCard = (cardKey: string, rating: 'again' | 'hard' | 'good') => {
    setStudyState((prev) => rateFlashcard(prev, cardKey, rating));
  };

  if (activeUnit) {
    return (
      <>
        <UnitReader
          unit={activeUnit}
          isCompleted={Boolean(studyState.completed[activeUnit.id])}
          onBack={() => setActiveUnitId(null)}
          onToggleComplete={handleToggleComplete}
          onNotify={notify}
        />
        {toast && <div className="toast">{toast}</div>}
      </>
    );
  }

  return (
    <div className="mobile-shell">
      <header className="top-header">
        <div>
          <h1 className="app-title">Commute Brief</h1>
          <p className="app-sub">40-min SDE, DSA &amp; CS Books · 100% Offline</p>
        </div>
        <span className="streak-chip">{studyState.streakDays}d streak</span>
      </header>

      <section className="stats-row" aria-label="Study progress">
        <div className="stat-card">
          <div className="stat-label">Completed</div>
          <div className="stat-val blue">
            {completedCount}/{catalog.length}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Today Pack</div>
          <div className="stat-val">~{todayPack.totalMinutes}m</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Recall Deck</div>
          <div className="stat-val gold">{flashcardDeck.length} Qs</div>
        </div>
      </section>

      {tab === 'today' && (
        <main>
          <div className="sec-head">
            <h2 className="sec-title">Pack #{todayPack.packNumber} — Bus Commute Mix</h2>
            <button type="button" className="btn-secondary" onClick={handleRotatePack}>
              Next Pack →
            </button>
          </div>

          <div className="card-stack">
            {todayPack.units.map((unit) => {
              const done = Boolean(studyState.completed[unit.id]);
              return (
                <button
                  key={unit.id}
                  type="button"
                  className={`unit-card ${done ? 'done' : ''}`}
                  onClick={() => setActiveUnitId(unit.id)}
                >
                  <div className="unit-meta">
                    <span className={`kind-badge kind-${unit.kind}`}>
                      {KIND_LABEL[unit.kind]}
                    </span>
                    <span className="time-pill">
                      {done ? '✓ Done · ' : ''}~{unit.estimated_minutes} min
                    </span>
                  </div>
                  <h3 className="unit-card-title">{unit.title}</h3>
                  <div className="unit-source">{unit.source_book}</div>
                  <p className="unit-snippet">{unit.intuition}</p>
                  <div className="tag-row">
                    {unit.tags.slice(0, 4).map((t) => (
                      <span key={t} className="tag">
                        #{t}
                      </span>
                    ))}
                  </div>
                </button>
              );
            })}
          </div>

          <div className="reader-block" style={{ marginTop: 16 }}>
            <h2>Active Recall Drill</h2>
            <p style={{ color: 'var(--text-sec)', fontSize: '0.86rem', marginBottom: 12 }}>
              Lock in what you read during the last 8 minutes of your ride with spaced-repetition
              SDE interview questions.
            </p>
            <button type="button" className="btn-primary" onClick={() => setTab('quiz')}>
              Start Recall Quiz ({flashcardDeck.length} cards)
            </button>
          </div>
        </main>
      )}

      {tab === 'library' && (
        <main>
          <input
            className="search-input"
            placeholder="Search DSA, OSTEP, DDIA, Dijkstra, MVCC, DP..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ marginBottom: 12 }}
          />

          <div className="chip-strip">
            {(
              [
                ['all', `All (${catalog.length})`],
                ['dsa_pattern', 'DSA & CP'],
                ['book_chapter', 'CS Books'],
                ['interview_drill', 'SDE Drills'],
                ['imported', `My Books (${userUnits.length})`],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`chip ${filterKind === key ? 'active' : ''}`}
                onClick={() => setFilterKind(key)}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="card-stack">
            {filteredCatalog.map((unit) => {
              const done = Boolean(studyState.completed[unit.id]);
              return (
                <button
                  key={unit.id}
                  type="button"
                  className={`unit-card ${done ? 'done' : ''}`}
                  onClick={() => setActiveUnitId(unit.id)}
                >
                  <div className="unit-meta">
                    <span className={`kind-badge kind-${unit.kind}`}>
                      {KIND_LABEL[unit.kind]}
                    </span>
                    <span className="time-pill">
                      {done ? '✓ ' : ''}~{unit.estimated_minutes}m
                    </span>
                  </div>
                  <h3 className="unit-card-title">{unit.title}</h3>
                  <div className="unit-source">{unit.source_book}</div>
                  <p className="unit-snippet">{unit.intuition}</p>
                </button>
              );
            })}
          </div>
        </main>
      )}

      {tab === 'quiz' && (
        <main>
          <FlashcardQuiz
            cards={flashcardDeck}
            studiedOnly={quizStudiedOnly}
            onToggleScope={setQuizStudiedOnly}
            onRate={handleRateCard}
          />
        </main>
      )}

      {tab === 'books' && (
        <main>
          <BookImporter
            importedUnits={userUnits}
            onImportUnits={handleImportUnits}
            onDeleteUnit={handleDeleteUserUnit}
            onOpenUnit={(u) => setActiveUnitId(u.id)}
          />
        </main>
      )}

      <nav className="bottom-nav" aria-label="Main navigation">
        <div className="bottom-nav-inner">
          {(
            [
              ['today', '40m', 'Today'],
              ['library', '{}', 'Library'],
              ['quiz', 'Q/A', 'Recall'],
              ['books', '+MD', 'Books'],
            ] as const
          ).map(([key, icon, label]) => (
            <button
              key={key}
              id={`nav-${key}`}
              type="button"
              className={`nav-item ${tab === key ? 'active' : ''}`}
              onClick={() => setTab(key)}
            >
              <span className="nav-icon">{icon}</span>
              <span>{label}</span>
            </button>
          ))}
        </div>
      </nav>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
