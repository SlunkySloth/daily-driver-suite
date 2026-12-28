import type { CardMastery, QA, StudyState, StudyUnit } from '../types';

export const DEFAULT_STUDY_STATE: StudyState = {
  completed: {},
  cardMastery: {},
  streakDays: 0,
  lastStudyDate: null,
  packOffset: 0,
};

export function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export function addDaysIso(baseIso: string, days: number): string {
  const d = new Date(`${baseIso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export interface DailyCommutePack {
  packNumber: number;
  units: StudyUnit[];
  totalMinutes: number;
  dueCardsCount: number;
}

/**
 * Composes a balanced ~40-minute commute pack:
 * 1 Book Chapter (~20m, prioritizing user-imported chapters first)
 * + 1 DSA/CP Pattern (~12m)
 * + 1 SDE Interview Drill (~8m).
 */
export function composeCommutePack(
  catalog: StudyUnit[],
  state: StudyState,
  today: string = todayIso(),
): DailyCommutePack {
  const pickForKind = (kind: StudyUnit['kind']): StudyUnit | undefined => {
    const candidates = catalog.filter((u) => u.kind === kind);
    if (candidates.length === 0) return undefined;
    // Prioritize user-ingested unread chapters, then built-in unread, then wrap around
    const unread = candidates.filter((u) => !state.completed[u.id]);
    const orderedUnread = [
      ...unread.filter((u) => u.is_user_ingested),
      ...unread.filter((u) => !u.is_user_ingested),
    ];
    if (orderedUnread.length > 0) {
      return orderedUnread[state.packOffset % orderedUnread.length];
    }
    return candidates[state.packOffset % candidates.length];
  };

  const units: StudyUnit[] = [];
  for (const kind of ['book_chapter', 'dsa_pattern', 'interview_drill'] as const) {
    const chosen = pickForKind(kind);
    if (chosen) units.push(chosen);
  }

  const totalMinutes = units.reduce((sum, u) => sum + u.estimated_minutes, 0);
  const dueCards = getFlashcardDeck(catalog, state, true, today).filter((c) => c.isDue);
  const completedPacks = Math.floor(Object.keys(state.completed).length / 3) + 1;

  return {
    packNumber: completedPacks,
    units,
    totalMinutes,
    dueCardsCount: dueCards.length,
  };
}

export interface FlashcardItem {
  cardKey: string;
  unitId: string;
  unitTitle: string;
  unitKind: StudyUnit['kind'];
  qa: QA;
  isDue: boolean;
  intervalDays: number;
}

export function getFlashcardDeck(
  catalog: StudyUnit[],
  state: StudyState,
  studiedOnly: boolean,
  today: string = todayIso(),
): FlashcardItem[] {
  const sourceUnits = studiedOnly
    ? catalog.filter((u) => Boolean(state.completed[u.id]))
    : catalog;

  const cards: FlashcardItem[] = [];
  for (const unit of sourceUnits) {
    unit.active_recall.forEach((qa, idx) => {
      const cardKey = `${unit.id}::${idx}`;
      const mastery = state.cardMastery[cardKey];
      const isDue = !mastery || mastery.nextDue <= today;
      cards.push({
        cardKey,
        unitId: unit.id,
        unitTitle: unit.title,
        unitKind: unit.kind,
        qa,
        isDue,
        intervalDays: mastery?.intervalDays ?? 0,
      });
    });
  }

  // Due cards first, then least-reviewed
  return cards.sort((a, b) => {
    if (a.isDue !== b.isDue) return a.isDue ? -1 : 1;
    return a.intervalDays - b.intervalDays;
  });
}

export function rateFlashcard(
  state: StudyState,
  cardKey: string,
  rating: 'again' | 'hard' | 'good',
  today: string = todayIso(),
): StudyState {
  const prev = state.cardMastery[cardKey];
  let nextInterval = 1;
  let nextReps = (prev?.reps ?? 0) + 1;

  if (rating === 'again') {
    nextInterval = 1;
    nextReps = 0;
  } else if (rating === 'hard') {
    nextInterval = Math.max(2, Math.round((prev?.intervalDays ?? 1) * 1.5));
  } else {
    const prevInt = prev?.intervalDays ?? 0;
    nextInterval = prevInt === 0 ? 3 : prevInt === 3 ? 7 : Math.min(30, prevInt * 2);
  }

  const updated: CardMastery = {
    cardKey,
    intervalDays: nextInterval,
    nextDue: addDaysIso(today, nextInterval),
    reps: nextReps,
  };

  return {
    ...state,
    cardMastery: {
      ...state.cardMastery,
      [cardKey]: updated,
    },
  };
}

export function toggleUnitCompleted(
  state: StudyState,
  unitId: string,
  today: string = todayIso(),
): StudyState {
  const nextCompleted = { ...state.completed };
  if (nextCompleted[unitId]) {
    delete nextCompleted[unitId];
    return { ...state, completed: nextCompleted };
  }

  nextCompleted[unitId] = { completedOn: today, reviews: 1 };
  let streakDays = state.streakDays;
  if (state.lastStudyDate === today) {
    streakDays = Math.max(1, streakDays);
  } else if (state.lastStudyDate === addDaysIso(today, -1)) {
    streakDays += 1;
  } else {
    streakDays = 1;
  }

  return {
    ...state,
    completed: nextCompleted,
    streakDays,
    lastStudyDate: today,
  };
}

/**
 * Splits a user-pasted or uploaded Markdown/text book chapter into ~20-minute
 * commute reading chunks directly offline on the phone.
 */
export function ingestUserChapterText(
  bookTitle: string,
  chapterTitle: string,
  rawText: string,
  chunkMinutes = 20,
): StudyUnit[] {
  const cleaned = rawText.replace(/\r\n/g, '\n').trim();
  if (!cleaned) return [];

  const targetWords = Math.max(300, chunkMinutes * 175);
  const paragraphs = cleaned.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean);

  const chunks: string[] = [];
  let current: string[] = [];
  let currentWords = 0;

  for (const para of paragraphs) {
    const words = para.split(/\s+/).length;
    if (current.length > 0 && currentWords + words > targetWords) {
      chunks.push(current.join('\n\n'));
      current = [para];
      currentWords = words;
    } else {
      current.push(para);
      currentWords += words;
    }
  }
  if (current.length > 0) chunks.push(current.join('\n\n'));

  const slug = `${bookTitle}-${chapterTitle}`
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 40);
  const stamp = Date.now().toString(36);

  return chunks.map((chunkText, idx) => {
    const wordCount = chunkText.split(/\s+/).length;
    const estMin = Math.max(3, Math.min(35, Math.round(wordCount / 175)));
    const headings = chunkText
      .split('\n')
      .filter((line) => /^#{1,3}\s+/.test(line))
      .map((line) => line.replace(/^#{1,3}\s+/, '').trim());

    const partLabel = chunks.length > 1 ? ` (Part ${idx + 1}/${chunks.length})` : '';
    const firstPara = chunkText.split(/\n{2,}/)[0]?.replace(/^#+\s*/, '').slice(0, 260) ?? '';

    const recall: QA[] =
      headings.length > 0
        ? headings.slice(0, 3).map((h) => ({
            question: `Explain the core mechanism behind "${h}" from ${chapterTitle} in your own words.`,
            answer: `Re-check the "${h}" section in this chapter and verify you can state both the invariant/tradeoff and one concrete failure mode without looking.`,
            hint: `From ${bookTitle}`,
          }))
        : [
            {
              question: `What is the single most important takeaway or invariant from ${chapterTitle}${partLabel}?`,
              answer: `Summarize the key concept from memory in 2–3 sentences, then compare against the chapter text above.`,
              hint: `From ${bookTitle}`,
            },
          ];

    return {
      id: `user-${slug}-${stamp}-${idx + 1}`,
      track: 'my-books',
      kind: 'book_chapter',
      title: `${chapterTitle}${partLabel}`,
      source_book: bookTitle.trim() || 'My Imported Book',
      estimated_minutes: estMin,
      intuition: firstPara,
      core_concepts: headings.length > 0 ? headings : ['Imported reading chunk — see full chapter text below.'],
      ascii_diagram: '',
      worked_example: '',
      python_code: '',
      cpp_code: '',
      common_pitfalls: [],
      active_recall: recall,
      practice_problems: [],
      tags: ['imported-book', 'commute-chunk'],
      invariant: '',
      complexity: '',
      is_user_ingested: true,
      raw_text: chunkText,
    };
  });
}
