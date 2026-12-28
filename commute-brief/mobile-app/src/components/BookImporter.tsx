import { useState, type ChangeEvent, type FormEvent } from 'react';
import { ingestUserChapterText } from '../logic/studyEngine';
import type { StudyUnit } from '../types';

interface BookImporterProps {
  importedUnits: StudyUnit[];
  onImportUnits: (units: StudyUnit[]) => void;
  onDeleteUnit: (unitId: string) => void;
  onOpenUnit: (unit: StudyUnit) => void;
}

export function BookImporter({
  importedUnits,
  onImportUnits,
  onDeleteUnit,
  onOpenUnit,
}: BookImporterProps) {
  const [bookTitle, setBookTitle] = useState('');
  const [chapterTitle, setChapterTitle] = useState('');
  const [chunkMinutes, setChunkMinutes] = useState('20');
  const [rawText, setRawText] = useState('');

  const handleFilePick = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setRawText(text);
    if (!chapterTitle.trim()) {
      setChapterTitle(file.name.replace(/\.(md|txt|markdown)$/i, '').replace(/[-_]+/g, ' '));
    }
    if (!bookTitle.trim()) {
      setBookTitle('My Imported Book');
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!rawText.trim()) return;
    const chunks = ingestUserChapterText(
      bookTitle || 'My Imported Book',
      chapterTitle || 'Book Chapter',
      rawText,
      Math.max(5, Number(chunkMinutes) || 20),
    );
    if (chunks.length > 0) {
      onImportUnits(chunks);
      setChapterTitle('');
      setRawText('');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <section className="reader-block" style={{ marginTop: 0 }}>
        <h2>Import Book Chapter (.md / .txt)</h2>
        <p style={{ color: 'var(--text-sec)', fontSize: '0.85rem', marginBottom: 12 }}>
          Drop any textbook chapter (OSTEP, DDIA, CLRS, System Design notes) right on your phone.
          Long chapters automatically split into ~20-minute bus chunks and queue at the top of Today.
        </p>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <input
            type="file"
            accept=".md,.txt,.markdown,text/plain,text/markdown"
            onChange={handleFilePick}
            style={{ fontSize: '0.84rem', color: 'var(--text-sec)' }}
          />
          <input
            className="text-input"
            placeholder="Book title (e.g. DDIA / OSTEP / CLRS)"
            value={bookTitle}
            onChange={(e) => setBookTitle(e.target.value)}
          />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 96px', gap: 8 }}>
            <input
              className="text-input"
              placeholder="Chapter title (e.g. Ch 7: Transactions)"
              value={chapterTitle}
              onChange={(e) => setChapterTitle(e.target.value)}
            />
            <input
              className="text-input"
              type="number"
              min={5}
              max={40}
              value={chunkMinutes}
              onChange={(e) => setChunkMinutes(e.target.value)}
              title="Minutes per commute chunk"
            />
          </div>
          <textarea
            className="text-area"
            placeholder="Paste chapter Markdown or plain text here (or pick a .md / .txt file above)..."
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
          />
          <button type="submit" className="btn-primary">
            Split Into Commute Chunks &amp; Queue
          </button>
        </form>
      </section>

      <section className="reader-block" style={{ marginTop: 0 }}>
        <h2>Your Imported Chapters ({importedUnits.length})</h2>
        {importedUnits.length === 0 ? (
          <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
            No custom book chapters imported yet. All 18 built-in CS books, DSA/CP patterns, and SDE
            interview drills are ready in Today &amp; Library.
          </p>
        ) : (
          <div className="card-stack">
            {importedUnits.map((unit) => (
              <div
                key={unit.id}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 10,
                  padding: '10px 12px',
                  borderRadius: 10,
                  background: '#0a101d',
                  border: '1px solid var(--border)',
                }}
              >
                <div style={{ cursor: 'pointer', flex: 1 }} onClick={() => onOpenUnit(unit)}>
                  <div style={{ fontWeight: 600, fontSize: '0.92rem' }}>{unit.title}</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    {unit.source_book} · ~{unit.estimated_minutes}m
                  </div>
                </div>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => onDeleteUnit(unit.id)}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
