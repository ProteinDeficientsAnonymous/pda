import { useId, useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import { AuthReplaySkippedError } from '@/api/authReplaySkipped';
import { SUGGESTION_BODY_MAX, useSubmitSuggestion } from '@/api/suggestions';
import { Button } from '@/components/ui/Button';
import { Textarea } from '@/components/ui/Textarea';
import { cn } from '@/utils/cn';

import { AnonymousToggle } from './AnonymousToggle';

interface Props {
  questionId: string | null;
  placeholder: string;
  onSent?: () => void;
}

export function NoteComposer({ questionId, placeholder, onSent }: Props) {
  const fieldId = useId();
  const [body, setBody] = useState('');
  const [anonymous, setAnonymous] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const submit = useSubmitSuggestion();

  function send() {
    const trimmed = body.trim();
    if (!trimmed) {
      setError('write a little something first');
      return;
    }
    setError(null);
    submit.mutate(
      { body: trimmed, questionId, anonymous },
      {
        onSuccess: () => {
          setSent(true);
          onSent?.();
        },
        onError: (err) => {
          setError(
            err instanceof AuthReplaySkippedError
              ? "you've been signed back in — tap send note again"
              : extractApiErrorOr(err, "couldn't send — try again"),
          );
        },
      },
    );
  }

  return (
    <div>
      <div
        aria-hidden={sent}
        inert={sent}
        className={cn(
          'grid transition-all duration-500 ease-in-out',
          sent ? 'grid-rows-[0fr] opacity-0' : 'grid-rows-[1fr] opacity-100',
        )}
      >
        <div className="overflow-hidden">
          <div>
            <Textarea
              id={fieldId}
              label="your note"
              placeholder={placeholder}
              value={body}
              maxLength={SUGGESTION_BODY_MAX}
              onChange={(e) => {
                setBody(e.target.value);
              }}
            />
            <div className="mt-2 flex items-start justify-between gap-4">
              <AnonymousToggle checked={anonymous} onChange={setAnonymous} />
              <Button
                className="shrink-0 rounded-full"
                onClick={send}
                disabled={submit.isPending || sent}
              >
                send note
              </Button>
            </div>
            {error ? (
              <p role="alert" className="text-destructive mt-1 text-sm">
                {error}
              </p>
            ) : null}
          </div>
        </div>
      </div>
      {sent ? <p role="status">got it, thank you for sharing</p> : null}
    </div>
  );
}
