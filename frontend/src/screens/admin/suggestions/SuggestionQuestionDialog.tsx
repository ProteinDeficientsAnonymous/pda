import type { SyntheticEvent } from 'react';
import { useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import {
  type AdminQuestion,
  useCreateSuggestionQuestion,
  useUpdateSuggestionQuestion,
} from '@/api/suggestionsAdmin';
import { Button } from '@/components/ui/Button';
import { DateTimePicker } from '@/components/ui/DateTimePicker';
import { Dialog } from '@/components/ui/Dialog';
import { Textarea } from '@/components/ui/Textarea';

interface Props {
  open: boolean;
  onClose: () => void;
  existing?: AdminQuestion | undefined;
}

export function SuggestionQuestionDialog(props: Props) {
  if (!props.open) return null;
  return <DialogBody key={props.existing?.id ?? 'new'} {...props} />;
}

function DialogBody({ open, onClose, existing }: Props) {
  const create = useCreateSuggestionQuestion();
  const update = useUpdateSuggestionQuestion(existing?.id ?? '');
  const initialCloses = existing?.closesAt?.toISOString() ?? null;
  const [text, setText] = useState(existing?.text ?? '');
  const [closesAt, setClosesAt] = useState<string | null>(initialCloses);
  const [error, setError] = useState<string | null>(null);
  const busy = create.isPending || update.isPending;

  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    setError(null);
    const trimmed = text.trim();
    if (!trimmed) {
      setError('question required');
      return;
    }
    try {
      if (existing) {
        const patch: { text?: string; closes_at?: string | null } = {};
        if (trimmed !== existing.text) patch.text = trimmed;
        if (closesAt !== initialCloses) patch.closes_at = closesAt;
        if (Object.keys(patch).length > 0) await update.mutateAsync(patch);
      } else {
        await create.mutateAsync({ text: trimmed, closes_at: closesAt });
      }
      onClose();
    } catch (err) {
      setError(extractApiErrorOr(err, "couldn't save — try again"));
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title={existing ? 'edit question' : 'add question'}>
      <form onSubmit={(e) => void onSubmit(e)} className="flex flex-col gap-3">
        <Textarea
          label="question"
          value={text}
          onChange={(e) => {
            setText(e.target.value);
          }}
          maxLength={300}
          rows={3}
        />
        <DateTimePicker
          label="closes"
          optional
          value={closesAt}
          onChange={setClosesAt}
          disablePast
        />
        {closesAt ? (
          <Button
            variant="ghost"
            type="button"
            onClick={() => {
              setClosesAt(null);
            }}
          >
            clear date
          </Button>
        ) : null}
        {error ? (
          <p role="alert" className="text-destructive text-sm">
            {error}
          </p>
        ) : null}
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose} disabled={busy} type="button">
            cancel
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? 'saving…' : 'save'}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
