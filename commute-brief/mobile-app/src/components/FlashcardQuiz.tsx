import { useState } from 'react';
import { KIND_LABEL } from '../types';
import type { FlashcardItem } from '../logic/studyEngine';

interface FlashcardQuizProps {
  cards: FlashcardItem[];
  studiedOnly: boolean;
  onToggleScope: (studiedOnly: boolean) => void;
  onRate: (cardKey: string, rating: 'again' | 'hard' | 'good') => void;
}

export function FlashcardQuiz({
  cards,
  studiedOnly,
  onToggleScope,
  onRate,
}: FlashcardQuizProps) {
  const [index, setIndex] = useState(0);
  const [showHint, setShowHint] = useState(false);
  const [showAnswer, setShowAnswer] = useState(false);

  const safeIndex = cards.length > 0 ? index % cards.length : 0;
  const current = cards[safeIndex];

  const handleRate = (rating: 'again' | 'hard' | 'good') => {
    if (!current) return;
    onRate(current.cardKey, rating);
    setShowHint(false);
    setShowAnswer(false);
    setIndex((i) => (cards.length > 1 ? (i + 1) % cards.length : 0));
  };

  return (
    <div>
      <div className="chip-strip">
        <button
          type="button"
          className={`chip ${!studiedOnly ? 'active' : ''}`}
          onClick={() => {
            onToggleScope(false);
            setIndex(0);
            setShowAnswer(false);
            setShowHint(false);
          }}
        >
          All SDE Cards
        </button>
        <button
          type="button"
          className={`chip ${studiedOnly ? 'active' : ''}`}
          onClick={() => {
            onToggleScope(true);
            setIndex(0);
            setShowAnswer(false);
            setShowHint(false);
          }}
        >
          Studied Units Only
        </button>
      </div>

      {!current ? (
        <div className="reader-block">
          <h2>No Studied Cards Yet</h2>
          <p>
            Mark your first Book Chapter or DSA Pattern done in <strong>Today</strong>, or switch to{' '}
            <strong>All SDE Cards</strong> to drill immediately.
          </p>
        </div>
      ) : (
        <div className="quiz-card">
          <div>
            <div className="unit-meta">
              <span className={`kind-badge kind-${current.unitKind}`}>
                {KIND_LABEL[current.unitKind]}
              </span>
              <span className="time-pill">
                Card {safeIndex + 1} / {cards.length} ·{' '}
                {current.isDue ? 'Due now' : `${current.intervalDays}d interval`}
              </span>
            </div>
            <div className="unit-source">{current.unitTitle}</div>
            <div className="quiz-question">{current.qa.question}</div>

            {showHint && current.qa.hint && (
              <p style={{ fontSize: '0.84rem', color: 'var(--gold)', marginTop: 8 }}>
                Hint: {current.qa.hint}
              </p>
            )}
          </div>

          {showAnswer ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="quiz-answer">{current.qa.answer}</div>
              <div className="rate-row">
                <button
                  type="button"
                  className="rate-btn rate-again"
                  onClick={() => handleRate('again')}
                >
                  Again (1d)
                </button>
                <button
                  type="button"
                  className="rate-btn rate-hard"
                  onClick={() => handleRate('hard')}
                >
                  Hard (2-3d)
                </button>
                <button
                  type="button"
                  className="rate-btn rate-good"
                  onClick={() => handleRate('good')}
                >
                  Good (3-7d+)
                </button>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 10 }}>
              {current.qa.hint && !showHint && (
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => setShowHint(true)}
                >
                  Hint
                </button>
              )}
              <button
                type="button"
                className="btn-primary"
                style={{ flex: 1 }}
                onClick={() => setShowAnswer(true)}
              >
                Reveal Answer
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
