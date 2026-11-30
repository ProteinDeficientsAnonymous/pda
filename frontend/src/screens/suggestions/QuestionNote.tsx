import { useState } from 'react';

import type { BoxQuestion } from '@/api/suggestions';
import { formatEventTime } from '@/utils/datetime';

import { NoteComposer } from './NoteComposer';
import { TapedNote } from './TapedNote';

export function QuestionNote({ question }: { question: BoxQuestion }) {
  const [open, setOpen] = useState(false);
  return (
    <TapedNote rotate="odd:-rotate-1 even:rotate-1">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => {
          setOpen((v) => !v);
        }}
        className="w-full text-start"
      >
        <span className="block text-base font-medium">{question.text}</span>
        <span className="text-muted mt-1 flex justify-between text-xs">
          <span>
            {question.closesAt
              ? `closes ${formatEventTime(question.closesAt, 'MMM d').toLowerCase()}`
              : null}
          </span>
          <span>tap to answer</span>
        </span>
      </button>
      {open ? (
        <div className="mt-3">
          <NoteComposer questionId={question.id} placeholder="your answer…" />
        </div>
      ) : null}
    </TapedNote>
  );
}
