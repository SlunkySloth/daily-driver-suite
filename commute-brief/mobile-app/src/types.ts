export type UnitKind = 'book_chapter' | 'dsa_pattern' | 'interview_drill';

export interface QA {
  question: string;
  answer: string;
  hint?: string;
}

export interface StudyUnit {
  id: string;
  track: string;
  kind: UnitKind;
  title: string;
  source_book: string;
  estimated_minutes: number;
  intuition: string;
  core_concepts: string[];
  ascii_diagram: string;
  worked_example: string;
  python_code: string;
  cpp_code: string;
  common_pitfalls: string[];
  active_recall: QA[];
  practice_problems: string[];
  tags: string[];
  invariant: string;
  complexity: string;
  is_user_ingested: boolean;
  raw_text: string;
}

export interface UnitProgress {
  completedOn: string; // YYYY-MM-DD
  reviews: number;
}

export interface CardMastery {
  cardKey: string; // `${unitId}::${index}`
  intervalDays: number;
  nextDue: string; // YYYY-MM-DD
  reps: number;
}

export interface StudyState {
  completed: Record<string, UnitProgress>;
  cardMastery: Record<string, CardMastery>;
  streakDays: number;
  lastStudyDate: string | null;
  packOffset: number;
}

export const KIND_LABEL: Record<UnitKind, string> = {
  book_chapter: 'Book Chapter',
  dsa_pattern: 'DSA & CP Pattern',
  interview_drill: 'SDE Interview Drill',
};
