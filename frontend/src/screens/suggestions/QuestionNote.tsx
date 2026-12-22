import { useState } from 'react';

import type { BoxQuestion } from '@/api/suggestions';
import { Chevron } from '@/components/ui/Chevron';
import { formatEventTime } from '@/utils/datetime';

import { NoteComposer } from './NoteComposer';

export function QuestionNote({ question }: { question: BoxQuestion }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="py-3">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => {
          setOpen((v) => !v);
        }}
        className="flex w-full items-center justify-between gap-3 text-start"
      >
        <span>
          <span className="block text-base">{question.text}</span>
          {question.closesAt ? (
            <span className="text-muted block text-xs">
              {`closes ${formatEventTime(question.closesAt, 'MMM d').toLowerCase()}`}
            </span>
          ) : null}
        </span>
        <Chevron open={open} className="text-muted" />
      </button>
      <div hidden={!open} className="mt-3">
        <NoteComposer questionId={question.id} placeholder="your answer…" />
      </div>
    </div>
  );
}
