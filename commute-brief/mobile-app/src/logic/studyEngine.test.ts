import { describe, expect, it } from 'vitest';
import curriculumData from '../data/curriculum.json';
import type { StudyUnit } from '../types';
import {
  DEFAULT_STUDY_STATE,
  composeCommutePack,
  getFlashcardDeck,
  ingestUserChapterText,
  rateFlashcard,
  toggleUnitCompleted,
} from './studyEngine';

const catalog = curriculumData as StudyUnit[];

describe('commute-brief offline SDE mobile study engine', () => {
  it('loads all 18 curated Book, DSA/CP, and SDE Interview units', () => {
    expect(catalog.length).toBe(18);
    expect(catalog.filter((u) => u.kind === 'book_chapter').length).toBe(6);
    expect(catalog.filter((u) => u.kind === 'dsa_pattern').length).toBe(6);
    expect(catalog.filter((u) => u.kind === 'interview_drill').length).toBe(6);
    for (const dsa of catalog.filter((u) => u.kind === 'dsa_pattern')) {
      expect(dsa.python_code.length).toBeGreaterThan(20);
      expect(dsa.cpp_code.length).toBeGreaterThan(20);
    }
  });

  it('composes a balanced ~40-minute commute pack across all 3 tracks', () => {
    const pack = composeCommutePack(catalog, DEFAULT_STUDY_STATE, '2026-12-28');
    expect(pack.units.map((u) => u.kind)).toEqual([
      'book_chapter',
      'dsa_pattern',
      'interview_drill',
    ]);
    expect(pack.totalMinutes).toBeGreaterThanOrEqual(34);
    expect(pack.totalMinutes).toBeLessThanOrEqual(46);
  });

  it('prioritizes user-imported book chapters and splits long chapters into chunks', () => {
    const longChapter = Array.from(
      { length: 24 },
      (_, i) => `## Section ${i + 1}\n\n` + 'word '.repeat(220),
    ).join('\n\n');
    const chunks = ingestUserChapterText('DDIA', 'Replication & Consensus', longChapter, 15);
    expect(chunks.length).toBeGreaterThanOrEqual(2);
    expect(chunks[0].is_user_ingested).toBe(true);

    const combined = [...chunks, ...catalog];
    const pack = composeCommutePack(combined, DEFAULT_STUDY_STATE, '2026-12-28');
    expect(pack.units[0].id).toBe(chunks[0].id);
  });

  it('tracks completions, streaks, and Leitner spaced-repetition card intervals', () => {
    let state = toggleUnitCompleted(DEFAULT_STUDY_STATE, catalog[0].id, '2026-12-28');
    expect(state.streakDays).toBe(1);
    const deck = getFlashcardDeck(catalog, state, true, '2026-12-28');
    expect(deck.length).toBeGreaterThan(0);

    state = rateFlashcard(state, deck[0].cardKey, 'good', '2026-12-28');
    expect(state.cardMastery[deck[0].cardKey].intervalDays).toBe(3);
    expect(state.cardMastery[deck[0].cardKey].nextDue).toBe('2026-12-31');

    state = rateFlashcard(state, deck[0].cardKey, 'again', '2026-12-31');
    expect(state.cardMastery[deck[0].cardKey].intervalDays).toBe(1);
  });
});
