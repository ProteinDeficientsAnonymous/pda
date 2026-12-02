import { useId, useState } from 'react';

import { extractApiErrorOr } from '@/api/apiErrors';
import { AuthReplaySkippedError } from '@/api/authReplaySkipped';
import { SUGGESTION_BODY_MAX, useSubmitSuggestion } from '@/api/suggestions';
import { Button } from '@/components/ui/Button';
import { Textarea } from '@/components/ui/Textarea';
import { Toggle } from '@/components/ui/Toggle';
import { cn } from '@/utils/cn';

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
              className="bg-paper border-paper-line bg-[linear-gradient(transparent_27px,var(--color-paper-line)_27px)] bg-size-[100%_28px] bg-local bg-position-[0_8px] leading-7"
            />
            <Toggle
              label={anonymous ? 'keep it anonymous' : 'include my name'}
              checked={anonymous}
              onChange={setAnonymous}
            />
            {anonymous ? (
              <p className="text-muted text-xs">include your name if you'd like us to follow up</p>
            ) : null}
            {error ? (
              <p role="alert" className="text-destructive mt-1 text-sm">
                {error}
              </p>
            ) : null}
            <Button
              className="mt-2 rounded-full"
              onClick={send}
              disabled={submit.isPending || sent}
            >
              send note
            </Button>
          </div>
        </div>
      </div>
      {sent ? <p role="status">got it, thank you for sharing</p> : null}
    </div>
  );
}
